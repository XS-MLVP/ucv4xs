"""Functional coverage model for the UnalignQueue DUT.

Coverage groups map one-to-one onto the behavior families and checkpoints in
`docs/spec/design/UnalignQueue.md` and the scenarios in
`docs/spec/verification/UnalignQueue.md`.  Every `CoverPointDef` keeps the
exact checkpoint ID in `description` so the batch checker can trace each
definition back to the design specification.

Traceability:

* C-RESET / UQ-RESET / S-RESET-EMPTY, S-RESET-INFLIGHT -> `reset`
* C-ADMIT / UQ-ADMIT / S-ADMIT-MATCH, S-ADMIT-MISMATCH,
  S-ADMIT-DUAL-DIFF-SQ, S-ADMIT-SQ-IDENTITY-256 -> `admit`
* C-CAPACITY / UQ-CAPACITY / S-CAP-FILL-FULL,
  S-CAP-FULL-CONSUME-SAME-CYCLE, S-CAP-EMPTY-NO-BYPASS -> `capacity`
* C-ORDER / UQ-ORDER / S-ORDER-SPARSE, S-ORDER-WRAP -> `order`
* C-PAGE / UQ-PAGE / S-PAGE-WALK, S-PAGE-TWO-SLOT -> `page`
* C-FORWARD / UQ-FORWARD / S-FORWARD-ACTIVE, S-FORWARD-CLEAR -> `forward`
* C-HOLD / UQ-HOLD / S-HOLD-BACKPRESSURE -> `hold`
* C-REDIRECT / UQ-REDIRECT / S-REDIRECT-* -> `redirect`
* C-REUSE / UQ-REUSE / S-REUSE-AFTER-CONSUME,
  S-REUSE-AFTER-CANCEL, S-REUSE-SAME-PAGE -> `reuse`
* C-IDLE / UQ-IDLE / S-IDLE-EMPTY, S-IDLE-DISABLED-PAYLOAD -> `idle`
* C-CONCURRENT / UQ-CONCURRENT / S-CONCURRENT-RANDOM -> `concurrent`

The deferred/process checkpoints C-EXIT-SCOPE and C-SOURCE-VERSION are tracked
in the non-DUT `open_scope` group below.  They are not sampled from hardware
signals and provide no functional coverage credit; they remain open/deferred
until the user or design owner supplies the missing decision (see verification
spec section 7).

Sampling rule: all functional groups are sampled from the same monitor/checker
snapshot that performs the independent comparison.  A bin hit is never used as
a substitute for a checked field comparison or for the completion obligation.
The sampling helpers below accept already-classified event codes from that
single consumption path; see each method's docstring for the encoding.

Per-group implementation contract (stimulus, phase, validity, comparison):

| Group | Scenarios (legal stimulus) | Sampling phase | Valid/compare condition |
|---|---|---|---|
| `admit` | S-ADMIT-MATCH, S-ADMIT-MISMATCH, S-ADMIT-DUAL-DIFF-SQ, S-ADMIT-SQ-IDENTITY-256 | RisingEdge after the pre-edge DriveStable snapshot | only when the checker compared both fromStaS1 ready outputs and the accepted entry identity |
| `capacity` | S-CAP-FILL-FULL, S-CAP-FULL-CONSUME-SAME-CYCLE, S-CAP-EMPTY-NO-BYPASS | RisingEdge after occupancy/head-fire comparison | only on cycles with a legal request attempt, full/empty observation or head consume |
| `order` | S-ORDER-SPARSE, S-ORDER-WRAP | RisingEdge after ordered head compare | only when an accepted entry or a real head consume was compared against the UID ledger |
| `page` | S-PAGE-WALK, S-PAGE-TWO-SLOT | RisingEdge snapshot for valid head and forwardValid=1 slots | only when paddr[47:0] of a valid output was compared; unallocated slots are never sampled as compared pages |
| `forward` | S-FORWARD-ACTIVE, S-FORWARD-CLEAR | RisingEdge pre-edge snapshot and post-event clear | only when forwardValid/forwardEntries were compared or a clear/re-publication event was verified |
| `hold` | S-HOLD-BACKPRESSURE | consecutive RisingEdge snapshots during toDeqModule.ready=0 | only when head/forward stability or the release consume was compared |
| `redirect` | S-REDIRECT-ZERO-AND-BLOCK, S-REDIRECT-EQUAL-CUTOFF, S-REDIRECT-PREFIX-SUFFIX, S-REDIRECT-CONSUME-WITH-CANCEL, S-REDIRECT-SQ-FLAGS-WRAP, S-REDIRECT-CONSECUTIVE | RisingEdge event plus pre-edge ready/head snapshot | only when both ready=0 blocking and the ledger cancellation set were compared |
| `reuse` | S-REUSE-AFTER-CONSUME, S-REUSE-AFTER-CANCEL, S-REUSE-SAME-PAGE | RisingEdge after slot re-publication and later head consume | only when the new UID fields were compared and old identity absence was checked |
| `reset` | S-RESET-EMPTY, S-RESET-INFLIGHT | reset assertion and subsequent RisingEdge snapshots | only when reset abort accounting (not consume) and post-reset new UID were compared |
| `idle` | S-IDLE-EMPTY, S-IDLE-DISABLED-PAYLOAD | RisingEdge pre-edge snapshot with valid=0 inputs | only when ready formula, no spurious head/forward and no-obligation for unallocated payload were checked |
| `concurrent` | S-CONCURRENT-RANDOM | per-RisingEdge ledger update after the full snapshot comparison | only when all channels were compared in the same cycle and the accepted/consumed/cancelled balance was updated |
| `open_scope` | S-EXIT-SCOPE, S-SOURCE-VERSION (deferred/gap) | never sampled from DUT hardware | process/document status only; no functional coverage credit and no bin hit means confirmed |

All functional groups use the default 100% goal, default weight and no ignored
bins; no bin is removed or weakened to obtain a green result.
"""

from __future__ import annotations

from toffee import Bin, CoverGroupDef, CoverPointDef, Execution


# ---------------------------------------------------------------------------
# Group definitions
# ---------------------------------------------------------------------------

# C-ADMIT: complete SQ identity matching and one-hot admission gate.
ADMIT = CoverGroupDef(
    "admit",
    (
        CoverPointDef(
            "entry_result",
            {
                "accept_lane0_match": Bin.values(0),
                "accept_lane1_match": Bin.values(1),
                "reject_mismatch_first_flag": Bin.values(2),
                "reject_mismatch_second_flag": Bin.values(3),
                "reject_mismatch_value": Bin.values(4),
                "dual_valid_diff_sq_lane0_accept": Bin.values(5),
                "dual_valid_diff_sq_lane1_accept": Bin.values(6),
                "no_request_idle": Bin.values(7),
                "reject_redirect_block": Bin.values(8),
                "reject_full_block": Bin.values(9),
            },
            description="C-ADMIT",
        ),
        CoverPointDef(
            "sq_first_flag",
            {"first_0": Bin.values(0), "first_1": Bin.values(1)},
            description="C-ADMIT",
        ),
        CoverPointDef(
            "sq_second_flag",
            {"second_0": Bin.values(0), "second_1": Bin.values(1)},
            description="C-ADMIT",
        ),
        CoverPointDef(
            "sq_value_class",
            {
                "value_0": Bin.values(0),
                "value_1": Bin.values(1),
                "value_mid": Bin.values(2),
                "value_62": Bin.values(3),
                "value_63": Bin.values(4),
            },
            description="C-ADMIT",
        ),
    ),
)

# C-CAPACITY: two-slot capacity, full blocking and no same-cycle full reuse.
CAPACITY = CoverGroupDef(
    "capacity",
    (
        CoverPointDef(
            "capacity_event",
            {
                "accept_first_entry": Bin.values(0),
                "accept_second_entry_full": Bin.values(1),
                "full_reject_without_consume": Bin.values(2),
                "full_reject_with_same_cycle_consume": Bin.values(3),
                "accept_after_consume_recovery": Bin.values(4),
                "empty_no_combinational_bypass": Bin.values(5),
                "empty_idle": Bin.values(6),
            },
            description="C-CAPACITY",
        ),
        CoverPointDef(
            "occupancy_before",
            {"empty": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-CAPACITY",
        ),
        CoverPointDef(
            "deq_fire",
            {"no_consume": Bin.values(0), "consume": Bin.values(1)},
            description="C-CAPACITY",
        ),
    ),
)

# C-ORDER: acceptance order, sparse SQ gaps and physical slot wrap.
ORDER = CoverGroupDef(
    "order",
    (
        CoverPointDef(
            "order_event",
            {
                "single_accept": Bin.values(0),
                "sparse_gap_accept": Bin.values(1),
                "sequential_accept": Bin.values(2),
                "consume_in_order": Bin.values(3),
                "backpressure_then_consume": Bin.values(4),
                "wrap_accept_slot0": Bin.values(5),
                "wrap_accept_slot1": Bin.values(6),
                "wrap_consume_round": Bin.values(7),
            },
            description="C-ORDER",
        ),
        CoverPointDef(
            "slot_index",
            {"slot0": Bin.values(0), "slot1": Bin.values(1)},
            description="C-ORDER",
        ),
    ),
)

# C-PAGE: 36-bit page number preservation and 12-bit offset isolation.
PAGE = CoverGroupDef(
    "page",
    (
        CoverPointDef(
            "page_pattern",
            {
                "zero_page": Bin.values(0),
                "all_ones_page": Bin.values(1),
                "walking_one_page": Bin.values(2),
                "walking_zero_page": Bin.values(3),
                "mixed_page": Bin.values(4),
            },
            description="C-PAGE",
        ),
        CoverPointDef(
            "input_offset",
            {"offset_zero": Bin.values(0), "offset_nonzero": Bin.values(1)},
            description="C-PAGE",
        ),
        CoverPointDef(
            "output_low12",
            {"zero_low12": Bin.values(0)},
            description="C-PAGE",
        ),
        CoverPointDef(
            "page_slot",
            {"slot0": Bin.values(0), "slot1": Bin.values(1)},
            description="C-PAGE",
        ),
    ),
)

# C-FORWARD: forward visibility and clearing after consume/cancel/reset.
FORWARD = CoverGroupDef(
    "forward",
    (
        CoverPointDef(
            "forward_state",
            {
                "none_active": Bin.values(0),
                "slot0_active": Bin.values(1),
                "slot1_active": Bin.values(2),
                "both_active": Bin.values(3),
            },
            description="C-FORWARD",
        ),
        CoverPointDef(
            "forward_clear_event",
            {
                "cleared_by_consume": Bin.values(0),
                "cleared_by_cancel": Bin.values(1),
                "cleared_by_reset": Bin.values(2),
                "published_new_uid_after_reuse": Bin.values(3),
            },
            description="C-FORWARD",
        ),
        CoverPointDef(
            "forward_compare_state",
            {
                "inactive_not_compared": Bin.values(0),
                "active_fields_compared": Bin.values(1),
                "cleared_old_identity_absent": Bin.values(2),
            },
            description="C-FORWARD",
        ),
    ),
)

# C-HOLD: backpressure stability and disabled-input isolation.
HOLD = CoverGroupDef(
    "hold",
    (
        CoverPointDef(
            "hold_event",
            {
                "backpressure_one_entry": Bin.values(0),
                "backpressure_two_entries": Bin.values(1),
                "disabled_payload_changed": Bin.values(2),
                "head_stable_during_backpressure": Bin.values(3),
                "release_consume_once": Bin.values(4),
                "release_drains_remaining": Bin.values(5),
            },
            description="C-HOLD",
        ),
        CoverPointDef(
            "hold_cycles_class",
            {"single_cycle": Bin.values(0), "multi_cycle": Bin.values(1), "extended_cycle": Bin.values(2)},
            description="C-HOLD",
        ),
    ),
)

# C-REDIRECT: needFlush/isNotBefore cancellation and input blocking.
REDIRECT = CoverGroupDef(
    "redirect",
    (
        CoverPointDef(
            "redirect_relation",
            {
                "zero_inflight": Bin.values(0),
                "equal_cutoff": Bin.values(1),
                "older_prefix_survives": Bin.values(2),
                "younger_suffix_cancelled": Bin.values(3),
                "consume_with_cancel_same_cycle": Bin.values(4),
                "consecutive_redirect": Bin.values(5),
                "sq_flag_boundary": Bin.values(6),
            },
            description="C-REDIRECT",
        ),
        CoverPointDef(
            "cancel_count",
            {"cancel_0": Bin.values(0), "cancel_1": Bin.values(1), "cancel_2": Bin.values(2)},
            description="C-REDIRECT",
        ),
        CoverPointDef(
            "redirect_ready_block",
            {"both_ready_zero": Bin.values(0)},
            description="C-REDIRECT",
        ),
        CoverPointDef(
            "redirect_cutoff_value",
            {"value_0": Bin.values(0), "value_mid": Bin.values(1), "value_63": Bin.values(2)},
            description="C-REDIRECT",
        ),
    ),
)

# C-REUSE: same-slot reuse after consume/cancel with new identity.
REUSE = CoverGroupDef(
    "reuse",
    (
        CoverPointDef(
            "reuse_event",
            {
                "after_consume_same_slot": Bin.values(0),
                "after_cancel_same_slot": Bin.values(1),
                "same_page_new_sqidx": Bin.values(2),
                "different_page_new_sqidx": Bin.values(3),
                "slot0_reused": Bin.values(4),
                "slot1_reused": Bin.values(5),
            },
            description="C-REUSE",
        ),
        CoverPointDef(
            "reuse_outcome",
            {
                "old_identity_not_published": Bin.values(0),
                "new_identity_consumed": Bin.values(1),
            },
            description="C-REUSE",
        ),
    ),
)

# C-RESET: reset aborts all old UIDs and is not a Deq consume.
RESET = CoverGroupDef(
    "reset",
    (
        CoverPointDef(
            "reset_state",
            {
                "empty": Bin.values(0),
                "inflight_one": Bin.values(1),
                "inflight_two": Bin.values(2),
                "under_backpressure": Bin.values(3),
                "after_wrap": Bin.values(4),
            },
            description="C-RESET",
        ),
        CoverPointDef(
            "reset_outcome",
            {
                "old_uid_aborted": Bin.values(0),
                "not_counted_as_consume": Bin.values(1),
                "new_uid_accepted_and_consumed": Bin.values(2),
                "no_old_identity_after_reset": Bin.values(3),
            },
            description="C-RESET",
        ),
    ),
)

# C-IDLE: empty/disabled behavior and absence of spurious output obligations.
IDLE = CoverGroupDef(
    "idle",
    (
        CoverPointDef(
            "idle_event",
            {
                "empty_ready_match": Bin.values(0),
                "empty_ready_mismatch": Bin.values(1),
                "disabled_payload_changed": Bin.values(2),
                "no_spurious_head_valid": Bin.values(3),
                "no_spurious_forward_valid": Bin.values(4),
                "unallocated_payload_not_compared": Bin.values(5),
            },
            description="C-IDLE",
        ),
        CoverPointDef(
            "idle_occupancy",
            {"empty": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-IDLE",
        ),
    ),
)

# C-CONCURRENT: mixed legal traffic, backpressure, redirect and drain conservation.
CONCURRENT = CoverGroupDef(
    "concurrent",
    (
        CoverPointDef(
            "concurrent_event",
            {
                "accept": Bin.values(0),
                "consume": Bin.values(1),
                "cancel": Bin.values(2),
                "backpressure": Bin.values(3),
                "wrap_round": Bin.values(4),
                "disabled_input": Bin.values(5),
                "drained_empty": Bin.values(6),
            },
            description="C-CONCURRENT",
        ),
        CoverPointDef(
            "ledger_balance",
            {"accepted_equals_consumed_plus_cancelled": Bin.values(0)},
            description="C-CONCURRENT",
        ),
        CoverPointDef(
            "outstanding_class",
            {"zero": Bin.values(0), "one": Bin.values(1), "two": Bin.values(2)},
            description="C-CONCURRENT",
        ),
    ),
)

# Non-DUT deferred scope checks: these points track the open decision status and
# are never sampled from hardware signals.  They must not be used as functional
# coverage credit.
OPEN_SCOPE = CoverGroupDef(
    "open_scope",
    (
        CoverPointDef(
            "exit_scope_status",
            {"open_deferred": Bin.values(0), "confirmed": Bin.values(1)},
            description="C-EXIT-SCOPE",
        ),
        CoverPointDef(
            "source_version_status",
            {"open_deferred": Bin.values(0), "confirmed": Bin.values(1)},
            description="C-SOURCE-VERSION",
        ),
    ),
)


# ---------------------------------------------------------------------------
# Sampling interface
# ---------------------------------------------------------------------------

def sq_value_class(value: int) -> int:
    """Encode a 6-bit SQ value into the boundary classes used by `admit`."""
    value = int(value) & 0x3F
    if value == 0:
        return 0
    if value == 1:
        return 1
    if value == 62:
        return 3
    if value == 63:
        return 4
    return 2


def page_pattern(paddr: int) -> int:
    """Encode paddr[47:12] into the page pattern classes used by `page`."""
    high = (int(paddr) >> 12) & ((1 << 36) - 1)
    if high == 0:
        return 0
    if high == (1 << 36) - 1:
        return 1
    if high & (high - 1) == 0:
        return 2
    if (~high) & ((1 << 36) - 1) & (((~high) & ((1 << 36) - 1)) - 1) == 0:
        return 3
    return 4


def redirect_cutoff_class(value: int) -> int:
    """Encode a 6-bit redirect cutoff value into 0/mid/63 classes."""
    value = int(value) & 0x3F
    if value == 0:
        return 0
    if value == 63:
        return 2
    return 1


class UnalignQueueCoverage:
    """Runtime coverage holder with explicit sampling entry points.

    Each functional group is instantiated once for the environment and sampled
    from the single monitor/checker consumption path.  The sampling methods
    accept the already-classified integer codes documented on each group; they
    never read DUT internals and never infer expected values.
    """

    def __init__(self) -> None:
        self.admit = ADMIT.instantiate("unalign_queue.admit")
        self.capacity = CAPACITY.instantiate("unalign_queue.capacity")
        self.order = ORDER.instantiate("unalign_queue.order")
        self.page = PAGE.instantiate("unalign_queue.page")
        self.forward = FORWARD.instantiate("unalign_queue.forward")
        self.hold = HOLD.instantiate("unalign_queue.hold")
        self.redirect = REDIRECT.instantiate("unalign_queue.redirect")
        self.reuse = REUSE.instantiate("unalign_queue.reuse")
        self.reset = RESET.instantiate("unalign_queue.reset")
        self.idle = IDLE.instantiate("unalign_queue.idle")
        self.concurrent = CONCURRENT.instantiate("unalign_queue.concurrent")
        self.groups = [
            self.admit,
            self.capacity,
            self.order,
            self.page,
            self.forward,
            self.hold,
            self.redirect,
            self.reuse,
            self.reset,
            self.idle,
            self.concurrent,
        ]

    @staticmethod
    def _sample(group, **fields) -> None:
        """Sample one group, tolerating keyword or mapping based APIs."""
        try:
            group.sample(**fields)
        except TypeError:
            group.sample(fields)

    def execution(self, backend) -> Execution:
        """Register all functional groups with an Execution backend."""
        return Execution(backend, coverage=self.groups)

    def sample_admit(self, entry_result: int, sq_first_flag: int, sq_second_flag: int, sq_value: int) -> None:
        """C-ADMIT: sample one compared admission event (codes in `admit`)."""
        self._sample(
            self.admit,
            entry_result=int(entry_result),
            sq_first_flag=int(sq_first_flag),
            sq_second_flag=int(sq_second_flag),
            sq_value_class=sq_value_class(sq_value),
        )

    def sample_capacity(self, capacity_event: int, occupancy_before: int, deq_fire: int) -> None:
        """C-CAPACITY: sample one compared capacity/gating event."""
        self._sample(
            self.capacity,
            capacity_event=int(capacity_event),
            occupancy_before=int(occupancy_before),
            deq_fire=int(deq_fire),
        )

    def sample_order(self, order_event: int, slot_index: int) -> None:
        """C-ORDER: sample one ordered accept/consume event."""
        self._sample(self.order, order_event=int(order_event), slot_index=int(slot_index))

    def sample_page(self, paddr: int, input_offset: int, output_low12: int, slot_index: int) -> None:
        """C-PAGE: sample one compared valid page output."""
        self._sample(
            self.page,
            page_pattern=page_pattern(paddr),
            input_offset=0 if (int(input_offset) & 0xFFF) == 0 else 1,
            output_low12=0 if (int(output_low12) & 0xFFF) == 0 else 1,
            page_slot=int(slot_index),
        )

    def sample_forward(self, forward_state: int, forward_clear_event: int, forward_compare_state: int) -> None:
        """C-FORWARD: sample one compared forward visibility snapshot/event."""
        self._sample(
            self.forward,
            forward_state=int(forward_state),
            forward_clear_event=int(forward_clear_event),
            forward_compare_state=int(forward_compare_state),
        )

    def sample_hold(self, hold_event: int, hold_cycles_class: int) -> None:
        """C-HOLD: sample one backpressure hold/release event."""
        self._sample(self.hold, hold_event=int(hold_event), hold_cycles_class=int(hold_cycles_class))

    def sample_redirect(self, redirect_relation: int, cancel_count: int, cutoff_value: int) -> None:
        """C-REDIRECT: sample one compared redirect/cancellation event."""
        self._sample(
            self.redirect,
            redirect_relation=int(redirect_relation),
            cancel_count=int(cancel_count),
            redirect_ready_block=0,
            redirect_cutoff_value=redirect_cutoff_class(cutoff_value),
        )

    def sample_reuse(self, reuse_event: int, reuse_outcome: int) -> None:
        """C-REUSE: sample one same-slot reuse event."""
        self._sample(self.reuse, reuse_event=int(reuse_event), reuse_outcome=int(reuse_outcome))

    def sample_reset(self, reset_state: int, reset_outcome: int) -> None:
        """C-RESET: sample one compared reset/abort event."""
        self._sample(self.reset, reset_state=int(reset_state), reset_outcome=int(reset_outcome))

    def sample_idle(self, idle_event: int, idle_occupancy: int) -> None:
        """C-IDLE: sample one compared idle/disabled-input snapshot."""
        self._sample(self.idle, idle_event=int(idle_event), idle_occupancy=int(idle_occupancy))

    def sample_concurrent(self, concurrent_event: int, outstanding_class: int, balanced: bool) -> None:
        """C-CONCURRENT: sample one mixed-scenario ledger event."""
        self._sample(
            self.concurrent,
            concurrent_event=int(concurrent_event),
            ledger_balance=0 if balanced else 1,
            outstanding_class=int(outstanding_class),
        )


__all__ = [
    "ADMIT",
    "CAPACITY",
    "ORDER",
    "PAGE",
    "FORWARD",
    "HOLD",
    "REDIRECT",
    "REUSE",
    "RESET",
    "IDLE",
    "CONCURRENT",
    "OPEN_SCOPE",
    "UnalignQueueCoverage",
    "sq_value_class",
    "page_pattern",
    "redirect_cutoff_class",
]
