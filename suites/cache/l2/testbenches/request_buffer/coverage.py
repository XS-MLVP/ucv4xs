"""RequestBuffer functional coverage for current native-DUT observations.

CoverPointDef bins count reached observations. Check results, oracle basis,
and per-UID completion belong to the consumer of the corresponding monitor
snapshot. The group descriptions name the contract checkpoints. The points
below are defined from the active leaf cases in the verification specification.

Selected crosses are finite coverpoints over observed combinations. Each
listed cell contributes a bin to the default 100% goal. G-CONSUMPTION shares
the leaf observations of CP-TARGET and CP-MERGE. Parent consumption, the
other OPEN checkpoints, and G-SIGNOFF are tracked in the verification matrix.
"""

from collections.abc import Hashable
from dataclasses import dataclass

from toffee import Bin, CoverGroupDef, CoverPointDef


@dataclass(frozen=True)
class CoveragePoint:
    name: str
    checkpoint: str
    scenarios: tuple[str, ...]
    observation: str
    bins: tuple[str, ...]

    def definition(self) -> CoverPointDef:
        return CoverPointDef(
            self.name,
            {label: Bin.values(code) for code, label in enumerate(self.bins, 1)},
            description=f"{self.checkpoint} {', '.join(self.scenarios)}. {self.observation}",
        )


POINTS_BY_GROUP = {
    "ingress": (
        CoveragePoint(
            "capacity", "CP-IN", ("S-IN-CAPACITY",),
            "Compare stable ingress ready and accepted UID against preceding "
            "live occupancy. Pair full rejection with real retirement at that edge "
            "and acceptance of the same offer in the next window.",
            ("empty_accept", "partial_accept", "three_accept", "full_blocked",
             "full_with_retirement_blocked", "accept_after_retirement"),
        ),
        CoveragePoint(
            "full_special", "CP-IN", ("S-IN-SPECIAL",),
            "At four live slots, compare accepted ingress and actual merge notice "
            "or same-block Hint history, with no new resident UID after the edge.",
            ("merge_accept", "duplicate_accept"),
        ),
    ),
    "ordinary": (
        CoveragePoint(
            "flow", "CP-FLOW", ("S-FLOW",),
            "Pair ordinary ingress acceptance with same-UID target handshake or "
            "post-edge residence. Compare snapshots with and without same-set s1.",
            ("direct", "direct_same_set_s1", "backpressure_store",
             "backpressure_store_same_set_s1"),
        ),
        CoveragePoint(
            "store", "CP-STORE", ("S-STORE",),
            "Track a newly accepted UID across the edge. Compare frozen payload "
            "and slot identity, with or without different-UID target retirement.",
            ("store", "store_with_other_retirement"),
        ),
        CoveragePoint(
            "address_mirror", "CP-BYPASS", ("S-BYPASS",),
            "Compare stable mirror tag/set to ingress payload, at both ingress "
            "valid levels, while a different-address UID actually transfers.",
            ("valid_other_address_transfer", "invalid_other_address_transfer"),
        ),
        CoveragePoint(
            "target", "CP-TARGET", ("S-TARGET",),
            "Distinguish valid while blocked from fire. Compare the 14 accepted "
            "fields and UID on real transfer, and retain the UID under backpressure.",
            ("presented_blocked", "direct_transfer", "resident_transfer"),
        ),
    ),
    "dependency": (
        CoveragePoint(
            "address", "CP-ADDR", ("S-ADDR",),
            "Use an isolated offered and accepted UID with indexed feedback. "
            "Distinguish same-block from same-set different-tag and replacement. "
            "Observe actual direct transfer or post-edge waitMS and later delivery.",
            ("req_tag", "multiple_conflicts", "same_set_other_tag", "other_set",
             "meta_tag_release_needed", "meta_tag_no_release_needed",
             "effective_will_free", "invalid_same_block"),
        ),
        CoveragePoint(
            "resource", "CP-RESOURCE", ("S-RESOURCE",),
            "Pair same-set 7/8 with actual ingress/target and slot qualification. "
            "Use raw MSHR history, current s2 and previous s2 for s3. Compare the "
            "retained UID and actual transfer after recovery.",
            ("seven_direct", "eight_mshr_store", "eight_s2_store", "eight_s3_store",
             "eight_will_free_store", "resident_eight_blocked", "resident_seven_transfer"),
        ),
        CoveragePoint(
            "wait_entry", "CP-WAIT", ("S-WAIT",),
            "Observe the first registered waitMP/waitMS for the accepted slot. "
            "Isolate each pipeline input cause in the stable pre-edge frame.",
            ("mainpipe_0", "mainpipe_1", "same_set_s1", "same_set_target_transfer"),
        ),
        CoveragePoint(
            "wait_update", "CP-WAIT", ("S-WAIT",),
            "For the same resident UID, compare pre/post waitMP and waitMS. "
            "Distinguish indexed release and valid drop from a 01 recomputation. "
            "Pair release with and without a new same-set s1 event.",
            ("effective_release", "valid_drop_without_release", "recompute_changes_mask",
             "effective_release_with_same_set_s1"),
        ),
        CoveragePoint(
            "fourth_request", "CP-SLOT", ("S-SLOT-FLOW", "S-SLOT-SHORT", "S-SLOT-LONG"),
            "Require three actual low slots and matching committed ingress. "
            "Compare transfer and settled slot transition for the same UID. "
            "Separate direct, measured short residence and measured long residence.",
            ("direct_without_slot_3", "slot_3_short", "slot_3_long"),
        ),
    ),
    "hint": (
        CoveragePoint(
            "new_hint_boundaries", "CP-THROTTLE", ("S-HINT-NEW",),
            "Cross one/two occupied slots with prior-edge registered feedback "
            "counts of twelve/thirteen. In a nonduplicate Hint offer, compare "
            "actual acceptance or rejection against the two separate gates.",
            ("one_twelve_accept", "one_thirteen_blocked", "two_twelve_blocked",
             "two_thirteen_blocked"),
        ),
        CoveragePoint(
            "hint_feedback_transition", "CP-THROTTLE", ("S-HINT-NEW",),
            "Compare consecutive stable offers at occupancy one and the feedback "
            "sampling edge. Distinguish both directions from using current inputs early.",
            ("rising_before_sample", "rising_after_sample",
             "falling_before_sample", "falling_after_sample"),
        ),
        CoveragePoint(
            "hint_controls", "CP-THROTTLE", ("S-HINT-NEW", "S-HINT-RESIDENT"),
            "Use ordinary demand with Hint gates stressed and a retained Hint UID "
            "with an actual candidate. Observe stable presentation, cancellation "
            "and same-UID delivery after congestion recedes.",
            ("demand_accept", "resident_present_at_two", "resident_withdraw",
             "resident_recover"),
        ),
        CoveragePoint(
            "duplicate", "CP-DUP", ("S-HINT-DUP",),
            "Offer a Hint against live slot/MSHR history. Observe actual acceptance, "
            "independent notice and target events, and post-edge residence. "
            "Compare matching histories with one-condition near misses.",
            ("slot_match", "mshr_match", "full_match", "other_tag_store",
             "other_set_store", "invalid_feedback_store", "non_acq_feedback_store"),
        ),
    ),
    "merge": (
        CoveragePoint(
            "notification_target", "CP-MERGE", ("S-MERGE",),
            "On stable Valid-only notice compare observed one-hot target and all "
            "six payload fields to the active MSHR generation and ingress snapshot.",
            ("target_0", "target_1", "target_15"),
        ),
        CoveragePoint(
            "grant", "CP-MERGE", ("S-MERGE",),
            "With a unique otherwise matching prefetch context, observe actual "
            "notification presence across all four legal Grant bit combinations.",
            ("grant_00_notify", "grant_01_notify", "grant_10_notify", "grant_11_silent"),
        ),
        CoveragePoint(
            "acquire_opcode", "CP-MERGE", ("S-MERGE",),
            "Compare Valid-only notice for each supported Acquire opcode, and "
            "check that its six payload fields reflect this offered task.",
            ("acquire_block_notify", "acquire_perm_notify"),
        ),
        CoveragePoint(
            "notify_filter", "CP-MERGE", ("S-MERGE",),
            "Control one filter at a time with a single-target history. Observe "
            "the stable notice valid bit and independently account for ordinary traffic.",
            ("invalid_ingress", "invalid_feedback", "other_set", "other_tag",
             "non_prefetch", "directory_hit", "already_merged", "ntot_vs_ntob"),
        ),
    ),
    "issue": (
        CoveragePoint(
            "candidate", "CP-CHOOSE", ("S-CHOOSE",),
            "Observe actual candidate enqueue/dequeue, eligible source slots and "
            "independent prior selection history. Compare ordinary handshakes separately.",
            ("empty_no_selection", "registered_first", "low_group_contended",
             "high_group_contended", "alternating_groups",
             "full_candidate_blocked", "same_edge_replacement"),
        ),
        CoveragePoint(
            "withdraw", "CP-WITHDRAW", ("S-WITHDRAW", "S-HINT-RESIDENT"),
            "Cross candidate withdrawal with both target ready values. Check no "
            "transfer for that UID and retention in the source slot. Compare "
            "qualified backpressure and actual reselection.",
            ("ready_low_withdraw", "ready_high_withdraw", "qualified_backpressure",
             "reselected"),
        ),
        CoveragePoint(
            "retirement", "CP-RELEASE", ("S-RELEASE",),
            "Compare the candidate's source state before and after target fire, "
            "blocked or withdrawn. Track same-slot reselection and genuinely new "
            "candidate snapshots through eventual delivery.",
            ("target_fire_retires", "backpressure_retains", "withdrawal_retains",
             "reselection_then_retirement", "different_slot_replacement"),
        ),
    ),
    "reset": (
        CoveragePoint(
            "low_phase", "CP-RESET", ("S-RESET",),
            "Capture the last live slot and candidate state before low-phase reset "
            "and the cleared state while clock remains low. Pair empty, partial, "
            "full waiting and registered-candidate histories.",
            ("empty", "partial", "full_waiting", "candidate"),
        ),
        CoveragePoint(
            "feedback_and_epoch", "CP-RESET", ("S-RESET",),
            "Observe nonzero registered feedback before a quiet reset edge and "
            "cleared feedback afterward. Observe the first subsequent transfer "
            "of a new-epoch UID and check for old-epoch leaks.",
            ("quiet_edge_clears_feedback", "new_epoch_transfer"),
        ),
    ),
}

GROUP_DEFINITIONS = {
    family: CoverGroupDef(family, tuple(point.definition() for point in points))
    for family, points in POINTS_BY_GROUP.items()
}

# The parent and execution obligations have no leaf observation to sample.
GAP_SCENARIOS = {
    "S-PARENT-A": "CP-TL-A",
    "S-PARENT-INGRESS": "CP-OPEN-INGRESS",
    "S-PARENT-FEEDBACK": "CP-OPEN-FEEDBACK",
    "S-PARENT-MERGE": "CP-OPEN-MERGE",
    "S-PARENT-CONSUME": "CP-OPEN-CONSUME",
    "S-PARENT-RESET": "CP-OPEN-RESET",
    "S-PARENT-LIVENESS": "CP-OPEN-LIVENESS",
    "S-CURRENT-EVIDENCE": "CP-OPEN-EXEC",
}

OUT_OF_DOMAIN_SCENARIOS = {"S-MERGE-INVALID": "CP-MERGE"}


def make_covergroups(*, capture=True):
    """Create the formal groups once per native execution for monitor sampling."""
    return {
        family: definition.instantiate(f"request_buffer.{family}", capture=capture)
        for family, definition in GROUP_DEFINITIONS.items()
    }


# Monitor-facing records. A missing internal observation is represented by
# None. A visible empty slot is a Slot() inside a complete four-slot snapshot.
@dataclass(frozen=True)
class Task:
    uid: Hashable
    set: int
    tag: int
    opcode: int

    @property
    def block(self) -> tuple[int, int]:
        return self.set, self.tag


@dataclass(frozen=True)
class Slot:
    task: Task | None = None
    eligible: bool | None = None
    wait_ms: int | None = None
    wait_mp: int | None = None


@dataclass(frozen=True)
class Feedback:
    valid: bool
    set: int
    req_tag: int
    meta_tag: int
    channel: int
    will_free: bool
    need_release: bool
    acq_or_prefetch: bool
    prefetch: bool
    directory_hit: bool
    merge_a: bool
    param: int
    grant: bool
    grant_last: bool


@dataclass(frozen=True)
class PipelineTask:
    set: int
    channel: int
    mshr_task: bool


@dataclass(frozen=True)
class State:
    slots: tuple[Slot, Slot, Slot, Slot] | None
    # -1 denotes a visible but empty candidate queue, None unavailable.
    # The valid slot index comes from the actual candidate one-hot identity.
    candidate: int | None
    congested: bool | None
    s3_valid: bool | None

    @property
    def occupancy(self) -> int | None:
        if self.slots is None:
            return None
        return sum(slot.task is not None for slot in self.slots)


@dataclass(frozen=True)
class EdgeObservation:
    """One actual edge, with one stable pre-edge frame and one settled post-state.

    offered and target are present exactly for their respective valid levels.
    Both addresses are (set, tag), sampled even when ingress valid is low.
    Merge valid and mask are captured from the same window, with no ready.
    Resolve offer identity through the monitor's transaction ledger and keep
    the provisional identity on retries. Match target identity against the
    captured payload. Route full payloads and wait masks from this same
    monitor frame to the checker before projecting the coverage fields.
    Candidate enq/deq come from real internal handshakes when visible.
    Only legal stimulus belongs on this coverage path.
    """
    cycle: int
    epoch: int
    reset: bool
    before: State
    after: State
    offered: Task | None
    ingress_ready: bool
    ingress_address: tuple[int, int]
    ingress_opcode: int
    ingress_param: int
    mirror_address: tuple[int, int]
    target: Task | None
    target_ready: bool
    merge_valid: bool
    merge_mask: int
    feedback: tuple[Feedback, ...]  # Physical order of the 16 MSHR inputs.
    pipe_valid: tuple[bool, bool]
    mainpipe_block: tuple[bool, bool]
    s1_set: int | None
    s2: PipelineTask | None
    enqueued: int | None  # -1 for no enqueue, None for no observation.
    dequeued: bool | None

    @property
    def accepted(self) -> Task | None:
        return self.offered if self.ingress_ready and not self.reset else None

    @property
    def transferred(self) -> Task | None:
        return self.target if self.target_ready and not self.reset else None

    @property
    def feedback_count(self) -> int:
        return sum(self.pipe_valid) + sum(row.valid for row in self.feedback)


# These are diagnostic separations of the pinned histories. The short case
# holds the slot for 11 edges (accept 1088, transfer 1099). The long case has
# outstanding feedback beyond 1135. The split is not a product latency limit.
SHORT_RESIDENCE_MAX = 16


def _slot_of(state: State, task: Task | None) -> int | None:
    if state.slots is None or task is None:
        return None
    return next(
        (i for i, slot in enumerate(state.slots)
         if slot.task is not None and slot.task.uid == task.uid),
        None,
    )


def _same_task(a: Task | None, b: Task | None) -> bool:
    return a is not None and b is not None and a.uid == b.uid


def _slot_at(state: State, index: int | None) -> Slot | None:
    if index is None or index < 0 or state.slots is None:
        return None
    return state.slots[index]


class RequestBufferCoverage:
    """Consume each real edge at the checker/monitor fanout once.

    The monitor consumer samples these transaction groups directly. It calls
    observe_edge for rising edges and
    observe_reset_assertion for a separate, settled low-phase assertion.
    The checker receives the same snapshots and compares payload, mask and
    completion in its own domain. These groups record reached events only.
    """
    def __init__(self, *, capture=True):
        self._groups = make_covergroups(capture=capture)
        self._codes = {
            point.name: (family, {label: value for value, label in enumerate(point.bins, 1)})
            for family, points in POINTS_BY_GROUP.items()
            for point in points
        }
        self._previous: EdgeObservation | None = None
        self._prior_feedback_count: int | None = None
        self._fourth: tuple[Hashable, int] | None = None
        self._contended_group: int | None = None
        self._withdrawn: set[Hashable] = set()
        self._reselected: set[Hashable] = set()
        self._reset_epoch: int | None = None
        self._new_epoch_accepts: set[Hashable] = set()
        self._sampled: set[tuple[str, str]] = set()

    @property
    def covergroups(self):
        return tuple(self._groups.values())

    def _record(self, point: str, label: str) -> None:
        identity = point, label
        if identity not in self._sampled:
            family, values = self._codes[point]
            # Every group source is required. Code zero is outside every
            # declared bin and records no hit for unrelated points.
            sample = {member.name: 0 for member in POINTS_BY_GROUP[family]}
            sample[point] = values[label]
            self._groups[family].sample(sample)
            self._sampled.add(identity)

    def observe_edge(self, edge: EdgeObservation) -> None:
        self._sampled.clear()
        previous = self._previous
        if previous is not None and edge.cycle != previous.cycle + 1:
            raise ValueError("coverage requires consecutive DUT edges")
        if len(edge.feedback) != 16:
            raise ValueError("coverage requires all 16 indexed MSHR feedback lanes")
        older_count = self._prior_feedback_count
        self._prior_feedback_count = previous.feedback_count if previous is not None else None
        self._previous = edge
        if edge.reset:
            self._observe_quiet_reset_edge(edge)
            return

        issued = edge.transferred
        allocated = _slot_of(edge.after, edge.accepted)
        if _same_task(edge.accepted, issued):
            allocated = None
        self._observe_ingress(edge, previous, allocated)
        self._observe_ordinary(edge, allocated)
        self._observe_dependency(edge, previous, allocated)
        self._observe_wait(edge, previous, allocated)
        self._observe_fourth(edge, allocated)
        self._observe_hint(edge, previous, older_count, allocated)
        self._observe_merge(edge)
        self._observe_issue(edge)
        if self._reset_epoch == edge.epoch:
            if edge.accepted is not None:
                self._new_epoch_accepts.add(edge.accepted.uid)
            if issued is not None and issued.uid in self._new_epoch_accepts:
                self._record("feedback_and_epoch", "new_epoch_transfer")
                self._new_epoch_accepts.clear()
                self._reset_epoch = None

    def _observe_ingress(self, edge, previous, allocated):
        offered = edge.offered
        used = edge.before.occupancy
        if offered is None or used is None:
            return
        if used == 4:
            if edge.accepted is None:
                self._record("capacity", "full_blocked")
                if self._retired(edge):
                    self._record("capacity", "full_with_retirement_blocked")
            elif edge.after.slots is not None and allocated is None:
                if edge.merge_valid:
                    self._record("full_special", "merge_accept")
                elif self._duplicate_sources(edge) and not _same_task(offered, edge.transferred):
                    self._record("full_special", "duplicate_accept")
            return
        if edge.accepted is None:
            return
        if allocated is not None or _same_task(offered, edge.transferred):
            label = {0: "empty_accept", 1: "partial_accept",
                     2: "partial_accept", 3: "three_accept"}[used]
            self._record("capacity", label)
            if (previous is not None and not previous.reset
                    and _same_task(previous.offered, offered)
                    and previous.accepted is None and previous.before.occupancy == 4
                    and self._retired(previous)):
                self._record("capacity", "accept_after_retirement")

    def _observe_ordinary(self, edge, allocated):
        issued = edge.transferred
        direct = _same_task(edge.accepted, issued)
        accepted = edge.accepted
        if edge.target is not None and not edge.target_ready:
            self._record("target", "presented_blocked")
        if issued is not None:
            if direct:
                self._record("target", "direct_transfer")
            elif _slot_of(edge.before, issued) is not None:
                self._record("target", "resident_transfer")
            if (edge.ingress_address == edge.mirror_address
                    and issued.block != edge.ingress_address):
                label = ("valid_other_address_transfer" if edge.offered is not None
                         else "invalid_other_address_transfer")
                self._record("address_mirror", label)
        if accepted is None:
            return
        same_set_s1 = edge.s1_set == accepted.set
        if direct and not edge.merge_valid:
            self._record("flow", "direct_same_set_s1" if same_set_s1 else "direct")
        if allocated is not None:
            self._record("store", "store")
            retired = _slot_of(edge.before, issued)
            if retired is not None and retired != allocated and self._retired(edge):
                self._record("store", "store_with_other_retirement")
            if not edge.target_ready and edge.before.candidate == -1:
                label = ("backpressure_store_same_set_s1" if same_set_s1
                         else "backpressure_store")
                self._record("flow", label)

    @staticmethod
    def _retired(edge):
        return (_slot_of(edge.before, edge.transferred) is not None
                and edge.after.slots is not None
                and _slot_of(edge.after, edge.transferred) is None)

    def _observe_dependency(self, edge, previous, allocated):
        task = edge.accepted
        if task is not None and not edge.merge_valid and task.opcode != 5:
            stored = _slot_at(edge.after, allocated)
            waiting = stored is not None and stored.wait_ms not in (None, 0)
            direct = _same_task(task, edge.transferred)
            rows = edge.feedback
            same_set = [row for row in rows if row.valid and row.set == task.set]
            req = [row for row in same_set if not row.will_free and row.req_tag == task.tag]
            meta = [
                row for row in same_set
                if not row.will_free and row.need_release and row.meta_tag == task.tag
                and row.req_tag != task.tag
            ]
            if waiting:
                if len(req) + len(meta) > 1:
                    self._record("address", "multiple_conflicts")
                elif req:
                    self._record("address", "req_tag")
                elif meta:
                    self._record("address", "meta_tag_release_needed")
            if direct and not req and not meta:
                controls = (
                    ("same_set_other_tag", any(
                        row.req_tag != task.tag and row.meta_tag != task.tag
                        for row in same_set)),
                    ("other_set", any(row.valid and row.set != task.set and row.req_tag == task.tag
                                      for row in rows)),
                    ("meta_tag_no_release_needed", any(
                        row.req_tag != task.tag and row.meta_tag == task.tag
                        and not row.need_release and not row.will_free for row in same_set)),
                    ("effective_will_free", any(
                        row.will_free and row.req_tag == task.tag for row in same_set)),
                    ("invalid_same_block", any(
                        not row.valid and row.set == task.set and row.req_tag == task.tag
                        for row in rows)),
                )
                # Preserve discriminating one-factor controls rather than giving a
                # single composite input credit for every incidental near miss.
                active = [label for label, present in controls if present]
                if len(active) == 1:
                    self._record("address", active[0])
            if (previous is not None and not req and not meta
                    and not any(edge.mainpipe_block) and edge.before.candidate == -1):
                mshr, s2, s3, releasing = self._resources(edge, previous, task.set)
                count = mshr + s2 + s3
                if count == 7 and direct:
                    self._record("resource", "seven_direct")
                if (count == 8 and stored is not None and stored.eligible is False
                        and stored.wait_ms == 0 and stored.wait_mp == 0 and edge.target_ready
                        and edge.s1_set != task.set):
                    if releasing:
                        self._record("resource", "eight_will_free_store")
                    elif s2 and not s3:
                        self._record("resource", "eight_s2_store")
                    elif s3 and not s2:
                        self._record("resource", "eight_s3_store")
                    elif not s2 and not s3:
                        self._record("resource", "eight_mshr_store")

        if previous is None or edge.before.slots is None:
            return
        for index, slot in enumerate(edge.before.slots):
            if slot.task is None or slot.task.opcode == 5:
                continue
            mshr, s2, s3, _ = self._resources(edge, previous, slot.task.set)
            count = mshr + s2 + s3
            next_slot = _slot_at(edge.after, index)
            if (count == 8 and slot.wait_ms == 0 and slot.wait_mp == 0
                    and edge.s1_set != slot.task.set
                    and next_slot is not None and next_slot.eligible is False
                    and _same_task(slot.task, next_slot.task)
                    and not _same_task(slot.task, edge.transferred)):
                self._record("resource", "resident_eight_blocked")
            if count == 7 and _same_task(slot.task, edge.transferred):
                self._record("resource", "resident_seven_transfer")

    @staticmethod
    def _resources(edge, previous, set_index):
        rows = [
            row for row in edge.feedback
            if row.valid and row.channel & 1 and row.set == set_index
        ]

        def qualifies(task):
            return (task is not None and task.set == set_index
                    and bool(task.channel & 1) and not task.mshr_task)

        s3 = previous is not None and qualifies(previous.s2)
        return len(rows), qualifies(edge.s2), s3, any(row.will_free for row in rows)

    def _observe_wait(self, edge, previous, allocated):
        first = _slot_at(edge.after, allocated)
        if first is not None and first.wait_ms is not None and first.wait_mp is not None:
            task = first.task
            same_set_fire = (
                edge.transferred is not None and edge.transferred.set == task.set
                and not _same_task(task, edge.transferred)
            )
            events = (
                ("mainpipe_0", edge.mainpipe_block[0]),
                ("mainpipe_1", edge.mainpipe_block[1]),
                ("same_set_s1", edge.s1_set == task.set),
                ("same_set_target_transfer", same_set_fire),
            )
            active = [label for label, happened in events if happened]
            if len(active) == 1:
                self._record("wait_entry", active[0])

        if edge.before.slots is None or edge.after.slots is None:
            return
        released = sum(1 << i for i, row in enumerate(edge.feedback) if row.valid and row.will_free)
        dropped = 0
        if previous is not None:
            dropped = sum(
                1 << i for i, (old, now) in enumerate(zip(previous.feedback, edge.feedback))
                if old.valid and not now.valid
            )
        for before, after in zip(edge.before.slots, edge.after.slots):
            if not _same_task(before.task, after.task):
                continue
            if None in (before.wait_ms, after.wait_ms, before.wait_mp, after.wait_mp):
                continue
            prior, current = before.wait_ms, after.wait_ms
            if before.wait_mp & 3 == 1:
                if (prior & released) and (current & ~prior):
                    self._record("wait_update", "recompute_changes_mask")
                continue
            if prior & released and (prior & released & current) == 0:
                label = ("effective_release_with_same_set_s1"
                         if edge.s1_set == before.task.set else "effective_release")
                self._record("wait_update", label)
            if prior & dropped and prior == current and not (prior & released):
                self._record("wait_update", "valid_drop_without_release")

    def _observe_fourth(self, edge, allocated):
        if edge.before.slots is None or edge.after.slots is None:
            self._fourth = None
            return
        watched = self._fourth
        if watched is not None:
            uid, start = watched
            old_slot, new_slot = edge.before.slots[3], edge.after.slots[3]
            if old_slot.task is None or old_slot.task.uid != uid:
                self._fourth = None
            elif not _same_task(old_slot.task, new_slot.task):
                if _same_task(old_slot.task, edge.transferred):
                    label = ("slot_3_short" if edge.cycle - start <= SHORT_RESIDENCE_MAX
                             else "slot_3_long")
                    self._record("fourth_request", label)
                self._fourth = None

        if (edge.accepted is None or edge.before.slots[3].task is not None
                or not all(slot.task is not None and slot.task.set == edge.accepted.set
                           and slot.task.tag != edge.accepted.tag for slot in edge.before.slots[:3])):
            return
        if (_same_task(edge.accepted, edge.transferred)
                and _slot_of(edge.after, edge.accepted) is None):
            self._record("fourth_request", "direct_without_slot_3")
        elif allocated == 3 and not _same_task(edge.accepted, edge.transferred):
            self._fourth = edge.accepted.uid, edge.cycle

    @staticmethod
    def _duplicate_sources(edge):
        hint = edge.offered
        if hint is None or edge.before.slots is None:
            return ()
        sources = []
        if any(slot.task is not None and slot.task.block == hint.block for slot in edge.before.slots):
            sources.append("slot_match")
        if any(row.valid and row.acq_or_prefetch and (row.set, row.req_tag) == hint.block
               for row in edge.feedback):
            sources.append("mshr_match")
        return tuple(sources)

    def _observe_hint(self, edge, previous, older_count, allocated):
        candidate = _slot_at(edge.before, edge.before.candidate)
        if candidate is not None and candidate.task is not None and candidate.task.opcode == 5:
            if edge.before.occupancy == 2 and _same_task(candidate.task, edge.target):
                self._record("hint_controls", "resident_present_at_two")
            if self._withdrawal(edge, candidate) and edge.before.congested is True:
                self._record("hint_controls", "resident_withdraw")
            if (_same_task(candidate.task, edge.transferred)
                    and candidate.task.uid in self._withdrawn and edge.before.congested is False):
                self._record("hint_controls", "resident_recover")

        offered = edge.offered
        used = edge.before.occupancy
        if offered is None or used is None:
            return
        prior_count = previous.feedback_count if previous is not None else None
        if offered.opcode != 5:
            if edge.accepted is not None and (used == 2 or prior_count == 13):
                self._record("hint_controls", "demand_accept")
            return

        sources = self._duplicate_sources(edge)
        if sources:
            if (len(sources) == 1 and edge.accepted is not None and edge.after.slots is not None
                    and allocated is None and not _same_task(offered, edge.transferred)
                    and not edge.merge_valid):
                self._record("duplicate", sources[0])
                if used == 4:
                    self._record("duplicate", "full_match")
            return
        if edge.before.slots is None:
            return
        if allocated is not None:
            resident = [slot.task for slot in edge.before.slots if slot.task is not None]
            controls = (
                ("other_tag_store", any(task.set == offered.set and task.tag != offered.tag
                                        for task in resident)),
                ("other_set_store", any(task.set != offered.set and task.tag == offered.tag
                                        for task in resident)),
                ("invalid_feedback_store", any(
                    not row.valid and row.acq_or_prefetch and (row.set, row.req_tag) == offered.block
                    for row in edge.feedback)),
                ("non_acq_feedback_store", any(
                    row.valid and not row.acq_or_prefetch and (row.set, row.req_tag) == offered.block
                    for row in edge.feedback)),
            )
            active = [label for label, present in controls if present]
            if len(active) == 1:
                self._record("duplicate", active[0])

        accepted = edge.accepted is not None
        boundaries = {
            (1, 12, True): "one_twelve_accept",
            (1, 13, False): "one_thirteen_blocked",
            (2, 12, False): "two_twelve_blocked",
            (2, 13, False): "two_thirteen_blocked",
        }
        label = boundaries.get((used, prior_count, accepted))
        registered_matches = edge.before.congested is (prior_count == 13)
        if label is not None and registered_matches:
            self._record("new_hint_boundaries", label)
        if (used != 1 or previous is None or previous.epoch != edge.epoch
                or not registered_matches):
            return
        transition = (prior_count, edge.feedback_count, accepted)
        before = {(12, 13, True): "rising_before_sample",
                  (13, 12, False): "falling_before_sample"}
        if transition in before and edge.after.congested is (edge.feedback_count == 13):
            self._record("hint_feedback_transition", before[transition])
        if previous.before.occupancy == 1 and previous.offered is not None:
            after = {(12, 13, 13, False): "rising_after_sample",
                     (13, 12, 12, True): "falling_after_sample"}
            history = older_count, prior_count, edge.feedback_count, accepted
            if (history in after and previous.offered.opcode == 5
                    and previous.before.congested is (older_count == 13)
                    and previous.after.congested is edge.before.congested):
                self._record("hint_feedback_transition", after[history])

    def _observe_merge(self, edge):
        if edge.ingress_opcode not in (6, 7):
            return
        set_index, tag = edge.ingress_address
        matches = []
        misses = []
        grants = []
        for index, row in enumerate(edge.feedback):
            if row.valid and row.will_free and not (row.grant and row.grant_last):
                # An inconsistent lifecycle probe has no legal merge credit.
                return
            filters = (
                ("invalid_feedback", row.valid),
                ("other_set", row.set == set_index),
                ("other_tag", row.req_tag == tag),
                ("non_prefetch", row.prefetch),
                ("directory_hit", not row.directory_hit),
                ("already_merged", not row.merge_a),
                ("ntot_vs_ntob", not (edge.ingress_param in (1, 2) and row.param == 0)),
            )
            failed = [name for name, passed in filters if not passed]
            if not failed:
                grants.append((index, row))
                if not (row.grant and row.grant_last):
                    matches.append(index)
            elif len(failed) == 1 and not (row.grant and row.grant_last):
                misses.append(failed[0])

        if edge.offered is None:
            if not edge.merge_valid and len(matches) == 1:
                self._record("notify_filter", "invalid_ingress")
            return
        if not edge.merge_valid:
            if len(grants) == 1 and not matches:
                self._record("grant", "grant_11_silent")
            if not grants and len(misses) == 1:
                self._record("notify_filter", misses[0])
            return
        if len(matches) != 1 or edge.merge_mask != (1 << matches[0]):
            return
        index = matches[0]
        if index in (0, 1, 15):
            self._record("notification_target", f"target_{index}")
        row = edge.feedback[index]
        self._record("grant", f"grant_{int(row.grant_last)}{int(row.grant)}_notify")
        label = "acquire_block_notify" if edge.ingress_opcode == 6 else "acquire_perm_notify"
        self._record("acquire_opcode", label)

    @staticmethod
    def _withdrawal(edge, candidate):
        return (edge.dequeued is True and candidate is not None and candidate.task is not None
                and edge.target is None
                and _slot_of(edge.after, candidate.task) == edge.before.candidate)

    def _observe_issue(self, edge):
        if edge.before.slots is None or edge.after.slots is None or edge.enqueued is None:
            self._contended_group = None
            return
        eligible = [
            index for index, slot in enumerate(edge.before.slots)
            if slot.task is not None and slot.eligible is True
            and (slot.task.opcode != 5 or edge.before.congested is False)
        ]
        old_index = edge.before.candidate
        candidate = _slot_at(edge.before, old_index)
        actual_deq = edge.dequeued is True
        if old_index == -1:
            if (not eligible and edge.enqueued == -1 and edge.target is None
                    and all(slot.task is None or slot.eligible is False for slot in edge.before.slots)):
                self._record("candidate", "empty_no_selection")
            if (len(eligible) == 1 and edge.enqueued == eligible[0] and edge.target is None
                    and edge.after.candidate == edge.enqueued):
                self._record("candidate", "registered_first")

        if edge.enqueued >= 0:
            enqueued_slot = edge.before.slots[edge.enqueued]
            if enqueued_slot.task is not None and enqueued_slot.task.uid in self._withdrawn:
                self._record("withdraw", "reselected")
                self._reselected.add(enqueued_slot.task.uid)
            if edge.enqueued in eligible:
                group = edge.enqueued // 2
                if group == 0 and {0, 1}.issubset(eligible):
                    self._record("candidate", "low_group_contended")
                if group == 1 and {2, 3}.issubset(eligible):
                    self._record("candidate", "high_group_contended")
                dual_group = any(index < 2 for index in eligible) and any(index >= 2 for index in eligible)
                if dual_group and self._contended_group is not None and group != self._contended_group:
                    self._record("candidate", "alternating_groups")
                self._contended_group = group if dual_group else None

        if candidate is None or candidate.task is None:
            return
        if actual_deq and edge.enqueued >= 0 and edge.after.candidate == edge.enqueued:
            self._record("candidate", "same_edge_replacement")
        if self._withdrawal(edge, candidate):
            label = "ready_high_withdraw" if edge.target_ready else "ready_low_withdraw"
            self._record("withdraw", label)
            self._record("retirement", "withdrawal_retains")
            self._withdrawn.add(candidate.task.uid)
        elif (not edge.target_ready and _same_task(edge.target, candidate.task)
              and not actual_deq and _slot_of(edge.after, candidate.task) == old_index):
            self._record("withdraw", "qualified_backpressure")
            self._record("retirement", "backpressure_retains")
            if edge.enqueued == -1 and edge.after.candidate == old_index and eligible:
                self._record("candidate", "full_candidate_blocked")
        elif _same_task(edge.transferred, candidate.task) and self._retired(edge):
            self._record("retirement", "target_fire_retires")
            if candidate.task.uid in self._reselected:
                self._record("retirement", "reselection_then_retirement")
            if (actual_deq and edge.enqueued >= 0 and edge.enqueued != old_index
                    and edge.after.candidate == edge.enqueued
                    and edge.after.slots[edge.enqueued].task is not None):
                self._record("retirement", "different_slot_replacement")
            self._withdrawn.discard(candidate.task.uid)
            self._reselected.discard(candidate.task.uid)

    def observe_reset_assertion(self, *, new_epoch: int, before: State, settled: State) -> None:
        """Consume actual snapshots taken before and after reset while clock is low."""
        self._fourth = None
        self._contended_group = None
        self._withdrawn.clear()
        self._reselected.clear()
        self._reset_epoch = new_epoch
        self._new_epoch_accepts.clear()
        self._sampled.clear()
        if settled.occupancy != 0 or settled.candidate != -1 or before.slots is None:
            return
        used = before.occupancy
        if used == 0 and before.candidate == -1:
            self._record("low_phase", "empty")
        if 0 < used < 4 and before.candidate == -1:
            self._record("low_phase", "partial")
        if used == 4 and any(slot.wait_ms or slot.wait_mp for slot in before.slots):
            self._record("low_phase", "full_waiting")
        if before.candidate is not None and before.candidate >= 0:
            self._record("low_phase", "candidate")

    def _observe_quiet_reset_edge(self, edge):
        quiet_inputs = (edge.offered is None and not edge.target_ready
                        and edge.s1_set is None and edge.s2 is None
                        and not any(edge.mainpipe_block) and edge.feedback_count == 0)
        if (quiet_inputs and self._reset_epoch == edge.epoch
                and edge.before.congested is True and edge.before.s3_valid is True
                and edge.after.congested is False and edge.after.s3_valid is False):
            self._record("feedback_and_epoch", "quiet_edge_clears_feedback")
