"""Functional coverage for the fixed four-slot LCredit2Decoupled leaf.

The formal COV groups report observed local reachability.  Their descriptions
retain the current requirement, behavior-family, checkpoint and scenario IDs
from docs/spec/design and docs/spec/verification.  A hit is only a reached
observation; it does not establish an independent comparison, terminal
obligation or hardware pass.

Open integration and protocol obligations are listed separately in
``DEFERRED_OBLIGATIONS``.  They do not receive formal COV bins until an
independent contract makes them observable and legally constructible.
"""

from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef


# Physical field order from the current LCredit2Decoupled closure.  Keeping it
# here makes the coverage model importable before the transaction layer exists;
# later transaction code must use this same order.
OUTPUT_FIELDS = (
    "qos",
    "srcID",
    "txnID",
    "fwdNID",
    "fwdTxnID",
    "opcode",
    "addr",
    "ns",
    "doNotGoToSD",
    "retToSrc",
    "traceTag",
    "mpam_perfMonGroup",
    "mpam_partID",
    "mpam_mpamNS",
)

# COVERAGE-POLICY.json keeps Toffee's default positive weight and 100 percent
# goal for every formal group, point and explicit joint bin.  No bin or point is
# ignored or down-weighted.  Crosses are represented by named sparse bins, not
# an unconditional Cartesian product.
COVERAGE_POLICY = {
    "policy_id": "ucagent-default-coverage-v1",
    "default_goal": 100,
    "weight": 1,
    "ignore": False,
    "cross_scope": "explicit_named_sparse_bins",
}

# Sparse crosses are named joint bins.  The verification matrix identifies the
# legal histories that construct each row; an unconditional Cartesian product
# would include combinations such as a full FIFO with an already available
# source credit.  Every listed point and joint bin keeps Toffee's default
# positive weight and 100 percent goal.
_POINTS = {
    "COV-GRANT": {
        "registered": ("pulse",),
        "pulse_sequence": ("four_consecutive",),
        "capacity_x_release_x_grant": (
            "room_enabled_grant",
            "saturated_wait_no_grant",
            "saturated_release_no_grant",
            "room_disabled_no_grant",
        ),
        "release_then_registered": ("grant_next_edge_after_release",),
        "full_x_release_x_grant": ("full_wait_no_grant", "full_release_no_grant"),
        "state_x_registered_grant": (
            "state_0_no_grant",
            "state_1_no_grant",
            "state_3_no_grant",
            "state_2_grant",
        ),
        "state_x_transition_phase": (
            "enter_2_from_0_before_edge",
            "enter_2_from_1_before_edge",
            "enter_2_from_3_before_edge",
            "leave_2_for_0_before_edge",
            "leave_2_for_1_before_edge",
            "leave_2_for_3_before_edge",
            "enter_2_from_0_after_edge",
            "enter_2_from_1_after_edge",
            "enter_2_from_3_after_edge",
            "leave_2_for_0_after_edge",
            "leave_2_for_1_after_edge",
            "leave_2_for_3_after_edge",
        ),
        "grant_x_capture": ("grant_and_write", "grant_without_write"),
    },
    "COV-ACCEPT": {
        "balance_x_request_x_grant": (
            "old_credit_accept",
            "zero_credit_reject_no_grant",
            "zero_credit_reject_first_grant",
        ),
        "accept_x_write": ("accepted_and_written",),
        "write_sequence": ("consecutive_distinct_writes",),
        "state_x_ready_x_write": ("enabled_stalled_write", "disabled_stalled_write"),
    },
    "COV-FIFO": {
        "occupancy_x_ready_x_events": (
            "empty_ready_no_read",
            "empty_first_write_no_bypass",
            "full_stalled",
            "full_first_release",
            "middle_write_and_read",
            "middle_write_only",
            "middle_read_only",
        ),
        "write_wrap": ("write_3_to_0",),
        "read_wrap": ("read_3_to_0",),
    },
    "COV-DELIVER": {
        "valid_x_ready": ("waiting", "handshake"),
        "wait_x_handshake": (
            "no_wait",
            "after_one_stall",
            "after_multiple_stalls",
        ),
        "wait_x_write_x_handshake": ("after_stall_with_later_write",),
        "wait_x_write": ("later_write_while_waiting",),
        "single_field_change_at_handshake": OUTPUT_FIELDS,
        "opcode_at_handshake": ("opcode_high_bit_only",),
        "field_boundaries_at_handshake": (
            "opcode_bit4_change",
            "addr_bit44_change",
            "addr_bit0_change",
            "mpam_partID_bit8_change",
            "mpam_partID_bit0_change",
        ),
    },
    "COV-ZERO": {
        "zero_remove_x_ready_x_write": (
            "ready_low_no_write",
            "ready_low_write",
            "ready_high_no_write",
            "ready_high_write",
        ),
        "zero_remove_sequence": ("consecutive_zero_removals",),
        "queue_history": ("behind_stalled_nonzero",),
        "invalid_zero_read_x_ready": ("empty_ready_low", "empty_ready_high"),
    },
    "COV-RECLAIM": {
        "balance_x_occupancy_x_event": (
            "empty_with_credit_after_grant",
            "queued_at_last_credit_use",
            "grant_and_use_credit_still_pending",
            "remove_only_reclaim_held",
            "disabled_idle_credit_held",
        ),
    },
    "COV-RESET": {
        "pre_reset_credit_x_queue": ("idle", "credit_only", "data_only", "both"),
        "pre_state_x_async_controls": (
            "idle_quiet",
            "credit_only_quiet",
            "data_only_quiet",
            "both_quiet",
        ),
        "recovery_phase": (
            "hold_edge_quiet",
            "released_before_edge_quiet",
            "first_edge_grant",
            "first_post_reset_handshake",
        ),
    },
}

# One authoritative trace record per formal group.  Each ID is copied from the
# current signed specification, and observation identifies the actual object
# sampled by CoverageSampler.
COVERAGE_TRACE = {
    "COV-GRANT": {
        "requirements": ("LC2D-CREDIT", "LC2D-CAPACITY"),
        "behavior_groups": ("G-CREDIT-DISBURSEMENT", "G-CAPACITY-INVARIANT"),
        "checkpoints": ("CK-CREDIT", "CK-CAPACITY"),
        "scenarios": (
            "CASE-GRANT",
            "CASE-GRANT-STATE-PROBE",
            "CASE-BOUNDARY",
            "CASE-CAPACITY",
            "CASE-RECOVERY",
        ),
        "observation": (
            "registered io_in_lcrdv after each non-reset edge, pre-edge link "
            "state and capacity observations, io_reclaimLCredit, and optional "
            "internal count/inflight/pool/write only as diagnostic observations"
        ),
    },
    "COV-ACCEPT": {
        "requirements": ("LC2D-ACCEPT", "LC2D-CAPACITY"),
        "behavior_groups": ("G-INPUT-ADMISSION", "G-CAPACITY-INVARIANT"),
        "checkpoints": ("CK-ACCEPT", "CK-CAPACITY"),
        "scenarios": (
            "CASE-ACCEPT",
            "CASE-ACCEPT-NO-CREDIT",
            "CASE-CAPACITY",
        ),
        "observation": (
            "pre-edge io_in_flitv, io_state_state, io_out_ready and optional "
            "internal inflight/accept/request/write/write_data, followed by "
            "the real post-edge io_in_lcrdv and reclaim outputs"
        ),
    },
    "COV-FIFO": {
        "requirements": ("LC2D-FIFO", "LC2D-CAPACITY"),
        "behavior_groups": ("G-FIFO-STORAGE", "G-CAPACITY-INVARIANT"),
        "checkpoints": ("CK-FIFO", "CK-CAPACITY"),
        "scenarios": (
            "CASE-BOUNDARY",
            "CASE-FIFO-WRAP",
            "CASE-CAPACITY",
        ),
        "observation": (
            "pre-edge io_out_valid/io_out_ready and optional internal "
            "count/head_valid/write/read plus physical addresses on both "
            "sides of the edge"
        ),
    },
    "COV-DELIVER": {
        "requirements": ("LC2D-DELIVERY",),
        "behavior_groups": ("G-NONZERO-DELIVERY",),
        "checkpoints": ("CK-DELIVERY",),
        "scenarios": ("CASE-NORMAL", "CASE-DELIVERY-FIELDS"),
        "observation": (
            "pre-edge io_out_valid, io_out_ready and the complete fourteen "
            "physical output fields; wait duration and handshake transitions "
            "are tracked across consecutive real edges"
        ),
    },
    "COV-ZERO": {
        "requirements": ("LC2D-ZERO",),
        "behavior_groups": ("G-ZERO-CONSUME",),
        "checkpoints": ("CK-ZERO",),
        "scenarios": ("CASE-ZERO", "CASE-ZERO-EMPTY"),
        "observation": (
            "pre-edge raw opcode plus optional internal head_valid/read/address "
            "and the observed queue history reconstructed from actual writes; "
            "public io_out_valid low alone never implies zero removal"
        ),
    },
    "COV-RECLAIM": {
        "requirements": ("LC2D-RECLAIM",),
        "behavior_groups": ("G-RECLAIM-BOUNDARY",),
        "checkpoints": ("CK-RECLAIM",),
        "scenarios": ("CASE-RECLAIM",),
        "observation": (
            "io_reclaimLCredit together with io_in_lcrdv, optional internal "
            "inflight/count/accept/write/read and actual post-edge state"
        ),
    },
    "COV-RESET": {
        "requirements": ("LC2D-RESET",),
        "behavior_groups": ("G-RESET-BOUNDARY",),
        "checkpoints": ("CK-RESET",),
        "scenarios": ("CASE-RECOVERY",),
        "observation": (
            "settled snapshots before assertion, after asynchronous propagation "
            "without an edge, across reset-held edges, before the first edge "
            "after release and on the first new grant/handshake"
        ),
    },
}

# Obligations without a formal COV group.  A partial local observation in one
# of the groups above cannot close these independent obligations.
DEFERRED_OBLIGATIONS = {
    "CK-CAPACITY": {
        "requirement": "LC2D-CAPACITY",
        "behavior_group": "G-CAPACITY-INVARIANT",
        "scenario": "CASE-CAPACITY-PROOF",
        "status": "gap",
        "reason": (
            "finite local trajectories do not prove the cross-cycle invariant "
            "over all reset-reachable histories; OPEN-REACH-01"
        ),
    },
    "CK-FIFO": {
        "requirement": "LC2D-FIFO",
        "behavior_group": "G-FIFO-STORAGE",
        "scenario": "CASE-FIFO-EVENT-BINDING",
        "status": "gap",
        "reason": (
            "accept, do_enq, W0_en, pointer and zero-removal events are not "
            "top-level ports; OPEN-CHECKER-01"
        ),
    },
    "CK-LINK-STATE": {
        "requirement": "LC2D-LINK-STATE",
        "behavior_group": "G-CREDIT-SOURCE-BOUNDARY",
        "scenario": "CASE-LINK-STATE",
        "status": "gap",
        "reason": (
            "no independent LinkMonitor state table, legal transition set or "
            "connection trace for the current baseline; OPEN-SPEC-01"
        ),
    },
    "CK-SOURCE-CREDIT": {
        "requirement": "LC2D-SOURCE-CREDIT",
        "behavior_group": "G-CREDIT-SOURCE-BOUNDARY",
        "scenario": "CASE-SOURCE-CREDIT",
        "status": "gap",
        "reason": (
            "the source endpoint sampling, credit-use window, retention and "
            "cross-reset invalidation contract is absent; OPEN-SPEC-01/ENV-01"
        ),
    },
    "CK-FLIT-SEMANTICS": {
        "requirement": "LC2D-FLIT-SEMANTICS",
        "behavior_group": "G-FLIT-PROTOCOL",
        "scenario": "CASE-FLIT-SEMANTICS",
        "status": "gap",
        "reason": (
            "no independent opcode, field, address, alignment, MPAM or "
            "producer/consumer protocol contract; OPEN-SPEC-01"
        ),
    },
    "CK-PARENT-RECLAIM": {
        "requirement": "LC2D-PARENT-RECLAIM",
        "behavior_group": "G-RECLAIM-BOUNDARY",
        "scenario": "CASE-PARENT-RECLAIM",
        "status": "gap",
        "reason": (
            "the parent sampling, drain, reclaim and switch contract and "
            "LinkMonitor connection are absent; OPEN-SPEC-01/ENV-01"
        ),
    },
    "CK-RESET-COORDINATION": {
        "requirement": "LC2D-RESET-COORDINATION",
        "behavior_group": "G-RESET-BOUNDARY",
        "scenario": "CASE-RESET-COORDINATION",
        "status": "gap",
        "reason": (
            "clock/reset-tree connections, synchronized release and both-end "
            "old-history invalidation are not provided; OPEN-ENV-01"
        ),
    },
    "CK-SINK-PROGRESS": {
        "requirement": "LC2D-SINK-PROGRESS",
        "behavior_group": "G-SINK-PROGRESS",
        "scenario": "CASE-SINK-PROGRESS",
        "status": "gap",
        "reason": (
            "downstream ready generation, fairness, waiting bound and link "
            "closure responsibility are absent; OPEN-ENV-01"
        ),
    },
}

OUT_OF_DOMAIN_SCENARIOS = {
    "CASE-FIFO-LOCAL-FULL": (
        "local support-FIFO full replacement is not reset-reachable through "
        "the LCredit2Decoupled top-level ports and belongs to the FIFO owner"
    ),
    "CASE-PER-FLIT-RESPONSE": (
        "this cut has no per-flit response, replay or error port; response "
        "semantics belong to the upper interface owner"
    ),
}

# Independent leaf-rule basis remains open even when the finite inferred bins
# are reached and compared.
OPEN_RULE_BASIS = {
    "scenario": "CASE-LEAF-RULE-BASIS",
    "requirements": (
        "LC2D-CREDIT",
        "LC2D-ACCEPT",
        "LC2D-FIFO",
        "LC2D-CAPACITY",
        "LC2D-DELIVERY",
        "LC2D-ZERO",
        "LC2D-RECLAIM",
        "LC2D-RESET",
    ),
    "status": "gap",
    "reason": "OPEN-SPEC-01/OPEN-VERIFY-01: no confirmed independent leaf contract",
}

_BIN_VALUES = {
    group: {
        point: {label: value for value, label in enumerate(labels)}
        for point, labels in points.items()
    }
    for group, points in _POINTS.items()
}


def _point_description(group: str, point: str) -> str:
    trace = COVERAGE_TRACE[group]
    return (
        f"requirements={','.join(trace['requirements'])}; "
        f"behavior_groups={','.join(trace['behavior_groups'])}; "
        f"checkpoints={','.join(trace['checkpoints'])}; "
        f"scenarios={','.join(trace['scenarios'])}; "
        f"observation={trace['observation']}; point={point}"
    )


COVERAGE_DEFINITIONS = {
    group: CoverGroupDef(
        group,
        tuple(
            CoverPointDef(
                point,
                {label: Bin.values(value) for label, value in bins.items()},
                description=_point_description(group, point),
            )
            for point, bins in points.items()
        ),
    )
    for group, points in _BIN_VALUES.items()
}


def coverage_groups(*, capture: bool = True):
    """Create fresh runtime groups; isolated selfchecks use ``capture=False``."""
    return {
        group: definition.instantiate(
            f"l_credit2_decoupled.{group}", capture=capture
        )
        for group, definition in COVERAGE_DEFINITIONS.items()
    }


@dataclass(frozen=True)
class QueueObservation:
    """Optional samples of actual internal signals from the built DUT.

    Use ``None`` for an unavailable binding.  ``count``, ``inflight`` and
    ``pool`` are Q/I/P.  ``request`` is FIFO enqueue valid; ``write`` and
    ``read`` are actual RAM write enable and queue dequeue.  ``write_data`` is
    the raw RAM word and addresses are physical RAM indices.  ``head_valid`` is
    the unsuppressed FIFO dequeue valid.  Bits accept bool or native 0/1 values.
    """

    count: int | None = None
    inflight: int | None = None
    pool: int | None = None
    accept: bool | None = None
    request: bool | None = None
    write: bool | None = None
    read: bool | None = None
    head_valid: bool | None = None
    write_address: int | None = None
    read_address: int | None = None
    write_data: int | None = None


@dataclass(frozen=True)
class Snapshot:
    """One stable, simultaneous observation from the real monitor.

    ``flit_valid``, ``ready``, ``valid``, ``grant`` and ``reclaim`` are public
    control ports.  ``fields`` holds the actual valid output vector in
    ``OUTPUT_FIELDS`` order.  ``raw_opcode`` is the five-bit public readback,
    including the invalid value needed by the empty-read observation.  Invalid
    readback has no flit semantics.
    """

    reset: bool
    link_state: int
    flit_valid: bool
    ready: bool
    valid: bool
    grant: bool
    reclaim: bool
    fields: tuple[int, ...] | None = None
    raw_opcode: int | None = None
    queue: QueueObservation = QueueObservation()
    flit_word: int | None = None
    tick: int | None = None
    clock: int | None = None

    def __post_init__(self):
        if self.fields is not None and len(self.fields) != len(OUTPUT_FIELDS):
            raise ValueError(
                f"coverage snapshot requires all {len(OUTPUT_FIELDS)} output fields"
            )


_BOUNDARY_BIT_CHANGES = {
    ("opcode", 0x10): "opcode_bit4_change",
    ("addr", 1 << 44): "addr_bit44_change",
    ("addr", 1): "addr_bit0_change",
    ("mpam_partID", 1 << 8): "mpam_partID_bit8_change",
    ("mpam_partID", 1): "mpam_partID_bit0_change",
}


class CoverageSampler:
    """Manual coverage for one DUT execution and its chronological monitor.

    Pass real pre/post snapshots of every rising edge to ``sample_edge``, with
    driven inputs stable across the edge.  Invoke the asynchronous and link
    methods when a change propagates between edges.  The same monitor path
    supplies the checker with snapshots for independent comparison and
    identity/terminal accounting.  Do not bind a second trigger to these
    groups or substitute expected events for observed input/output values.
    """

    def __init__(self, *, capture: bool = True):
        self.groups = coverage_groups(capture=capture)
        self._clear_history()

    def _clear_history(self):
        self._grant_streak = 0
        self._previous_saturated_release = False
        self._previous_written_word = None
        self._previous_zero_read_address = None
        self._observed_zero_slots = set()
        self._pending_link = None
        self._waiting_fields = None
        self._wait_count = 0
        self._written_during_wait = False
        self._previous_delivery = None
        self._first_edge_after_release = False
        self._first_handshake_after_release = False

    def _sample(self, group, **hits):
        if not hits:
            return
        bins = _BIN_VALUES[group]
        # An inactive point has no matching bin.  Supplying every field also
        # keeps sparse event samples independent of the preceding sample.
        sample = dict.fromkeys(bins, -1)
        for point, label in hits.items():
            sample[point] = bins[point][label]
        self.groups[group].sample(sample)

    def sample_edge(self, before: Snapshot, after: Snapshot):
        """Record one rising edge, after output propagation has settled."""
        if before.reset != after.reset or before.link_state != after.link_state:
            raise ValueError("edge coverage requires stable reset and link inputs")
        if before.reset:
            if self._quiet(before) and self._quiet(after):
                self._sample("COV-RESET", recovery_phase="hold_edge_quiet")
            return

        self._sample_grant(before, after)
        self._sample_accept(before, after)
        self._sample_fifo(before, after)
        self._sample_delivery(before)
        self._sample_zero(before)
        self._sample_reclaim(before, after)
        if self._first_edge_after_release:
            self._first_edge_after_release = False
            if self._quiet(before) and not before.flit_valid and after.grant:
                self._sample("COV-RESET", recovery_phase="first_edge_grant")

    def sample_link_change(self, before: Snapshot, after: Snapshot):
        """Record actual link-code and grant snapshots with no edge between."""
        self._pending_link = None
        if before.reset or after.reset or before.flit_valid or after.flit_valid:
            return
        if before.link_state == 2 and after.link_state in (0, 1, 3) and before.grant:
            change = f"leave_2_for_{after.link_state}"
            grant_after_edge = False
        elif before.link_state in (0, 1, 3) and after.link_state == 2 and not before.grant:
            change = f"enter_2_from_{before.link_state}"
            grant_after_edge = True
        else:
            return
        self._pending_link = (after.link_state, change, grant_after_edge)
        if before.grant == after.grant:
            self._sample(
                "COV-GRANT", state_x_transition_phase=f"{change}_before_edge"
            )

    def _sample_grant(self, before, after):
        at = before.queue
        hits = {}
        self._grant_streak = self._grant_streak + 1 if after.grant else 0
        if after.grant:
            hits["registered"] = "pulse"
            if self._grant_streak == 4:
                hits["pulse_sequence"] = "four_consecutive"
            if at.write is not None:
                hits["grant_x_capture"] = (
                    "grant_and_write" if at.write else "grant_without_write"
                )

        enabled = before.link_state == 2
        if (enabled and after.grant) or (
            before.link_state in (0, 1, 3) and not after.grant
        ):
            result = "grant" if after.grant else "no_grant"
            hits["state_x_registered_grant"] = (
                f"state_{before.link_state}_{result}"
            )
        if self._pending_link is not None:
            state, change, grant = self._pending_link
            self._pending_link = None
            if (
                before.link_state == state
                and not before.flit_valid
                and after.grant == grant
            ):
                hits["state_x_transition_phase"] = f"{change}_after_edge"

        saturated = (
            enabled and at.count is not None and at.count == at.pool
        )
        saturated_release = saturated and at.read == 1 and not after.grant
        if enabled and after.grant:
            if self._previous_saturated_release:
                hits["release_then_registered"] = (
                    "grant_next_edge_after_release"
                )
            if (
                at.pool is not None
                and at.count is not None
                and at.pool > at.count
            ):
                hits["capacity_x_release_x_grant"] = "room_enabled_grant"
        elif saturated and not after.grant and at.read is not None:
            result = "release" if at.read else "wait"
            hits["capacity_x_release_x_grant"] = (
                f"saturated_{result}_no_grant"
            )
            if at.count == 4:
                hits["full_x_release_x_grant"] = (
                    f"full_{result}_no_grant"
                )
        elif (
            before.link_state in (0, 1, 3)
            and not after.grant
            and at.pool is not None
            and at.count is not None
            and at.pool > at.count
        ):
            hits["capacity_x_release_x_grant"] = "room_disabled_no_grant"
        self._previous_saturated_release = saturated_release
        self._sample("COV-GRANT", **hits)

    def _sample_accept(self, before, after):
        at = before.queue
        hits = {}
        written_word = None
        if before.flit_valid and at.inflight is not None:
            if at.inflight > 0 and at.accept == 1:
                hits["balance_x_request_x_grant"] = "old_credit_accept"
                if at.request == 1 and at.write == 1:
                    hits["accept_x_write"] = "accepted_and_written"
                    written_word = at.write_data
                    if not before.ready:
                        mode = "enabled" if before.link_state == 2 else "disabled"
                        hits["state_x_ready_x_write"] = f"{mode}_stalled_write"
            elif (
                at.inflight == 0
                and at.accept == 0
                and at.request == 0
                and at.write == 0
            ):
                if not after.grant:
                    hits["balance_x_request_x_grant"] = (
                        "zero_credit_reject_no_grant"
                    )
                elif not before.grant and at.count == 0:
                    hits["balance_x_request_x_grant"] = (
                        "zero_credit_reject_first_grant"
                    )
        if (
            written_word is not None
            and self._previous_written_word is not None
            and written_word != self._previous_written_word
        ):
            hits["write_sequence"] = "consecutive_distinct_writes"
        self._previous_written_word = written_word
        self._sample("COV-ACCEPT", **hits)

    def _sample_fifo(self, before, after):
        at, updated = before.queue, after.queue
        hits = {}
        if (
            at.count == 0
            and before.ready
            and at.read == 0
            and not before.valid
        ):
            if at.write == 1 and updated.count == 1 and after.valid:
                hits["occupancy_x_ready_x_events"] = "empty_first_write_no_bypass"
            elif at.write == 0:
                hits["occupancy_x_ready_x_events"] = "empty_ready_no_read"
        elif at.count == 4 and at.write == 0 and before.valid:
            if before.ready and at.read == 1 and updated.count == 3:
                hits["occupancy_x_ready_x_events"] = "full_first_release"
            elif not before.ready and at.read == 0 and updated.count == 4:
                hits["occupancy_x_ready_x_events"] = "full_stalled"
        elif at.count in (1, 2, 3):
            events = {
                (1, 1): "middle_write_and_read",
                (1, 0): "middle_write_only",
                (0, 1): "middle_read_only",
            }
            label = events.get((at.write, at.read))
            if label == "middle_write_and_read" and not (
                before.valid and before.ready
            ):
                label = None
            if label is not None:
                hits["occupancy_x_ready_x_events"] = label
        if (
            at.write == 1
            and at.write_address == 3
            and updated.write_address == 0
        ):
            hits["write_wrap"] = "write_3_to_0"
        if (
            at.read == 1
            and at.read_address == 3
            and updated.read_address == 0
        ):
            hits["read_wrap"] = "read_3_to_0"
        self._sample("COV-FIFO", **hits)

    def _sample_delivery(self, before):
        hits = {}
        fields = before.fields if before.valid else None
        if before.valid and not before.ready:
            hits["valid_x_ready"] = "waiting"
            if fields is None or self._waiting_fields != fields:
                self._wait_count = 0
                self._written_during_wait = False
            self._waiting_fields = fields
            self._wait_count += 1
            if before.queue.write == 1:
                hits["wait_x_write"] = "later_write_while_waiting"
                self._written_during_wait = True
        else:
            if before.valid:
                hits["valid_x_ready"] = "handshake"
                if not self._wait_count:
                    hits["wait_x_handshake"] = "no_wait"
                elif fields is not None and fields == self._waiting_fields:
                    length = (
                        "one_stall" if self._wait_count == 1 else "multiple_stalls"
                    )
                    hits["wait_x_handshake"] = f"after_{length}"
                    if self._written_during_wait:
                        hits["wait_x_write_x_handshake"] = (
                            "after_stall_with_later_write"
                        )
                self._sample_delivery_fields(fields, hits)
                if self._first_handshake_after_release:
                    self._first_handshake_after_release = False
                    self._sample(
                        "COV-RESET", recovery_phase="first_post_reset_handshake"
                    )
            self._waiting_fields = None
            self._wait_count = 0
            self._written_during_wait = False
        self._sample("COV-DELIVER", **hits)

    def _sample_delivery_fields(self, fields, hits):
        previous = self._previous_delivery
        self._previous_delivery = fields
        if fields is None:
            return
        if fields[OUTPUT_FIELDS.index("opcode")] == 0x10:
            hits["opcode_at_handshake"] = "opcode_high_bit_only"
        if previous is None:
            return
        changes = [
            (field, old ^ new)
            for field, old, new in zip(OUTPUT_FIELDS, previous, fields)
            if old != new
        ]
        if len(changes) == 1:
            hits["single_field_change_at_handshake"] = changes[0][0]
            boundary = _BOUNDARY_BIT_CHANGES.get(changes[0])
            if boundary is not None:
                hits["field_boundaries_at_handshake"] = boundary

    def _sample_zero(self, before):
        at = before.queue
        hits = {}
        zero_read = (
            at.head_valid == 1
            and before.raw_opcode == 0
            and at.read == 1
        )
        if zero_read and not before.valid:
            if at.write is not None:
                ready = "high" if before.ready else "low"
                write = "write" if at.write else "no_write"
                hits["zero_remove_x_ready_x_write"] = (
                    f"ready_{ready}_{write}"
                )
            if (
                self._previous_zero_read_address is not None
                and at.read_address is not None
                and at.read_address != self._previous_zero_read_address
            ):
                hits["zero_remove_sequence"] = "consecutive_zero_removals"
        self._previous_zero_read_address = (
            at.read_address if zero_read and not before.valid else None
        )

        if (
            before.valid
            and not before.ready
            and at.read == 0
            and at.read_address is not None
            and self._observed_zero_slots - {at.read_address}
        ):
            hits["queue_history"] = "behind_stalled_nonzero"
        if (
            at.count == 0
            and at.head_valid == 0
            and before.raw_opcode == 0
            and at.read == 0
            and not before.valid
        ):
            ready = "high" if before.ready else "low"
            hits["invalid_zero_read_x_ready"] = f"empty_ready_{ready}"

        # Each remembered slot comes from actual write data and an actual
        # address.  A missing observation cannot create a zero entry.
        if at.read is None or at.write is None:
            self._observed_zero_slots.clear()
        if at.read == 1:
            if at.read_address is None:
                self._observed_zero_slots.clear()
            else:
                self._observed_zero_slots.discard(at.read_address)
        if at.write == 1:
            if at.write_address is None:
                self._observed_zero_slots.clear()
            else:
                self._observed_zero_slots.discard(at.write_address)
                if (
                    at.write_data is not None
                    and ((at.write_data >> 60) & 0x1F) == 0
                ):
                    self._observed_zero_slots.add(at.write_address)
        self._sample("COV-ZERO", **hits)

    def _sample_reclaim(self, before, after):
        at, updated = before.queue, after.queue
        label = None
        if (
            after.grant
            and not after.reclaim
            and at.accept == 0
            and updated.count == 0
        ):
            label = "empty_with_credit_after_grant"
        elif at.inflight == 1 and at.accept == 1 and at.write == 1:
            if after.grant and not after.reclaim:
                label = "grant_and_use_credit_still_pending"
            elif (
                before.link_state != 2
                and not after.grant
                and after.reclaim
                and updated.count in (1, 2, 3, 4)
            ):
                label = "queued_at_last_credit_use"
        elif (
            not after.grant
            and at.accept == 0
            and before.reclaim == after.reclaim
        ):
            if at.read == 1 and at.write == 0:
                label = "remove_only_reclaim_held"
            elif (
                before.link_state != 2
                and at.read == 0
                and not after.reclaim
            ):
                label = "disabled_idle_credit_held"
        if label is not None:
            self._sample(
                "COV-RECLAIM", balance_x_occupancy_x_event=label
            )

    @staticmethod
    def _quiet(at):
        return not at.valid and not at.grant and at.reclaim

    def sample_reset_assertion(self, before: Snapshot, settled: Snapshot):
        """Sample assertion and settled outputs while no clock edge occurs."""
        if before.reset or not settled.reset:
            raise ValueError(
                "assertion coverage requires a low-to-high reset transition"
            )
        self._clear_history()
        count = before.queue.count
        credit = before.queue.inflight
        if count is not None and credit is not None:
            state = (
                ("both" if count else "credit_only")
                if credit
                else ("data_only" if count else "idle")
            )
            hits = {"pre_reset_credit_x_queue": state}
            if self._quiet(settled):
                hits["pre_state_x_async_controls"] = f"{state}_quiet"
            self._sample("COV-RESET", **hits)

    def sample_reset_release(self, before: Snapshot, settled: Snapshot):
        """Sample release before advancing the DUT to its next rising edge."""
        if not before.reset or settled.reset:
            raise ValueError(
                "release coverage requires a high-to-low reset transition"
            )
        self._first_edge_after_release = True
        self._first_handshake_after_release = True
        if self._quiet(before) and self._quiet(settled):
            self._sample(
                "COV-RESET", recovery_phase="released_before_edge_quiet"
            )
