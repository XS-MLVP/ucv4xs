"""CDPPrefetcher functional coverage over observed transactions.

Use one CDPCoverage per execution. A single monitor consumer calls the sample
methods with the same immutable snapshots it forwards to the independent
checker. None means observation unavailable or inapplicable. An offered
identity, matching fields, and a checker verdict are separate records.
"""

from toffee import Bin, CoverGroupDef, CoverPointDef


GOAL = 100
TRAIN, SEND = 0, 1
BANKS = ("meta", "count_low", "count_high")


def _point(name, checkpoint, scenarios, bins):
    return CoverPointDef(
        name,
        {label: Bin.values(value) for label, value in bins.items()},
        description=f"{checkpoint} | {', '.join(scenarios)}",
        goal=GOAL,
    )


def _group(name, *points):
    return CoverGroupDef(name, points, goal=GOAL)


def _numbered(prefix, count):
    return {f"{prefix}_{index}": index for index in range(count)}


# Selected crosses use a single joint point with explicit tuples encoded as integers.
# This allows the full goal without inventing impossible Cartesian combinations.
INGRESS = _group(
    "G-CDP-INGRESS",
    _point("lane", "CP-CDP-DETECT-ADMIT",
           ("SC-CDP-DETECT-GATE", "SC-CDP-DETECT-CAPACITY"), _numbered("lane", 4)),
    _point("detect_gate", "CP-CDP-DETECT-ADMIT", ("SC-CDP-DETECT-GATE",),
           {"eligible_enabled": 0, "ineligible_rejected": 1, "disabled_rejected": 2}),
    _point("detect_capacity_outcome", "CP-CDP-DETECT-ADMIT",
           ("SC-CDP-DETECT-CAPACITY",),
           {"full_no_pop_no_write": 0, "full_pop_no_write": 1,
            "one_free_low_only": 2, "two_free_both_committed": 3}),
    _point("detect_consumption", "CP-CDP-DETECT-ADMIT",
           ("SC-CDP-DETECT-GATE", "SC-CDP-DETECT-CAPACITY"),
           {"low": 0, "high": 1, "old_entry_enable_low": 2, "drained_after_partial": 3}),
    _point("training_queue_outcome", "CP-CDP-TRAIN-ADMIT",
           ("SC-CDP-TRAIN-FIFO", "SC-CDP-TRAIN-FULL"),
           {f"{queue}_{state}": 4 * branch + result
            for branch, queue in enumerate(("vpn", "filter"))
            for result, state in enumerate(
                ("empty_enqueue", "nonfull_replace", "full_no_pop", "full_pop")
            )}),
    _point("both_training_enqueues", "CP-CDP-TRAIN-ADMIT",
           ("SC-CDP-TRAIN-FIFO",), {"simultaneous": 1}),
)

DETECT = _group(
    "G-CDP-DETECT",
    _point("slot_candidate", "CP-CDP-DETECT-SLOTS",
           ("SC-CDP-DETECT-SLOTS", "SC-CDP-PREDICT-POLICY"),
           {f"slot_{slot}_{outcome}": 2 * slot + valid
            for slot in range(4) for valid, outcome in enumerate(("suppressed", "proposed"))}),
    _point("degree_capacity_outcome", "CP-CDP-DEGREE-COMMIT",
           ("SC-CDP-DEGREE-CAPACITY",),
           {"full": 0, "full_pop": 1, "one_physical_write": 2,
            "two_physical_writes": 3, "three_entries_committed": 4}),
    _point("degree_branch", "CP-CDP-DEGREE-COMMIT",
           ("SC-CDP-DEGREE-CAPACITY", "SC-CDP-DEGREE-ARB"), _numbered("branch", 3)),
    _point("degree_arbitration", "CP-CDP-DEGREE-COMMIT", ("SC-CDP-DEGREE-ARB",),
           {"idle": 0, "single_grant": 1, "partial_contention_grant": 2,
            "all_contend_grant": 3, "slot_reused": 4}),
)

VPN = _group(
    "G-CDP-VPN",
    _point("training_conflict", "CP-CDP-VPN-TRAIN", ("SC-CDP-VPN-CONFLICT",),
           {"same_key_wait": 0, "index_alias_pop": 1, "key_after_window_pop": 2}),
    _point("training_proposal", "CP-CDP-VPN-TRAIN", ("SC-CDP-VPN-CONFLICT",),
           {"new_main": 0, "new_sub": 1, "matched": 2}),
    _point("stable_lookup", "CP-CDP-VPN-STATE", ("SC-CDP-VPN-REFRESH",),
           _numbered("port", 5)),
    _point("table_update", "CP-CDP-VPN-STATE",
           ("SC-CDP-VPN-REFRESH", "SC-CDP-VPN-POLICY"),
           {"ordinary_write": 0, "refresh_overrides_proposal": 1, "write_after_refresh": 2}),
)

FILTER = _group(
    "G-CDP-FILTER",
    _point("training_access", "CP-CDP-FILTER-TRAIN",
           ("SC-CDP-FILTER-TRAIN", "SC-CDP-FILTER-POLICY"),
           {"demand_miss_no_write": 0, "evict_miss_allocate": 1,
            "demand_hit_write": 2, "evict_hit_write": 3}),
    _point("count_update", "CP-CDP-FILTER-TRAIN", ("SC-CDP-FILTER-TRAIN",),
           {f"{op}_from_{count}": 4 * increment + count
            for increment, op in enumerate(("decrement", "increment"))
            for count in range(4)}),
    _point("query_accept", "CP-CDP-FILTER-QUERY", ("SC-CDP-FILTER-QUERY-OWNER",),
           {"train": 0, "send": 1, "both_train_grant": 2, "both_send_grant": 3}),
    _point("query_consume", "CP-CDP-FILTER-QUERY", ("SC-CDP-FILTER-QUERY-OWNER",),
           {"train": 0, "send": 1, "train_then_send": 2, "send_then_train": 3}),
    _point("query_block_and_return", "CP-CDP-FILTER-QUERY",
           ("SC-CDP-FILTER-QUERY-OWNER", "SC-CDP-FILTER-QUERY-WRITE",
            "SC-CDP-FILTER-QUERY-SWEEP"),
           {"idle_no_return": 0, "train_write_blocks": 1,
            "train_write_blocks_with_prior_consume": 2, "sweep_blocks": 3,
            "idle_with_prior_consume": 4}),
)

TRANSLATE = _group(
    "G-CDP-TRANSLATE",
    _point("allocation", "CP-CDP-SEND-ALLOC", ("SC-CDP-SEND-ALLOC",),
           {"new_page": 0, "same_line_rejected": 1, "same_page_other_line": 2,
            "full": 3, "full_with_release": 4, "slot_reused": 5, "last_slot": 6}),
    _point("request_accept", "CP-CDP-TLB-REQUEST", ("SC-CDP-TLB-REQUEST",),
           {"stalled": 0, "no_stall": 1, "after_one_stall": 2,
            "after_multiple_stalls": 3, "accept_with_reload": 4}),
    _point("retry_progress", "CP-CDP-TLB-MISS-RETRY", ("SC-CDP-TLB-RETRY",),
           {"first_miss_arms_retry": 0, "timer_9_ineligible": 1, "timer_10_eligible": 2,
            "retry_stalled": 3, "retry_accepted": 4,
            "retry_released_on_miss": 5, "retry_translated": 6}),
    _point("response_and_effect", "CP-CDP-TLB-RESULT-PMP",
           ("SC-CDP-TLB-MAP", "SC-CDP-TLB-PROTECT"),
           {"clean_translated": 0, "gpf_released": 1, "pf_released": 2,
            "af_released": 3, "pbmt_1_released": 4, "pbmt_2_released": 5,
            "pmp_ld_released": 6, "pmp_mmio_released": 7}),
    _point("translation_identity", "CP-CDP-TLB-RESULT-PMP", ("SC-CDP-TLB-MAP",),
           {"same_page_distinct_offsets": 0, "adjacent_virtual_pages": 1,
            "different_va_same_pa": 2}),
    _point("pmp_phase_change", "CP-CDP-TLB-RESULT-PMP", ("SC-CDP-TLB-PROTECT",),
           {"prior_allow_current_block": 0, "prior_block_current_allow": 1}),
)

L2 = _group(
    "G-CDP-L2",
    _point("result_handshake", "CP-CDP-L2-RESULT",
           ("SC-CDP-L2-FILTER", "SC-CDP-L2-STALL"),
           {"tag_miss_accepted": 0, "count_2_accepted": 1,
            "count_3_released_ready_low": 2, "count_3_released_ready_high": 3,
            "offer_stalled": 4, "stalled_identity_recontends": 5}),
)

SRAM = _group(
    "G-CDP-SRAM",
    _point("mbist_write", "CP-CDP-SRAM-ACCESS",
           ("SC-CDP-SRAM-MASK", "SC-CDP-SRAM-SELECT-HOLD"),
           {f"{bank}_{mode}": 5 * index + event
            for index, bank in enumerate(BANKS)
            for event, mode in enumerate(("full", "one_way", "alternating", "unselected", "held"))}),
    _point("mbist_readback_bank", "CP-CDP-SRAM-ACCESS",
           ("SC-CDP-SRAM-MASK",), {bank: index for index, bank in enumerate(BANKS)}),
    _point("mbist_readback_row", "CP-CDP-SRAM-ACCESS", ("SC-CDP-SRAM-MASK",),
           {"first": 0, "last": 1, "interior": 2}),
    _point("mbist_address_selection", "CP-CDP-SRAM-ACCESS", ("SC-CDP-SRAM-MASK",),
           {"different_address_pins": 1}),
    _point("functional_access", "CP-CDP-SRAM-ACCESS", ("SC-CDP-SRAM-SELECT-HOLD",),
           {"write_blocks_read": 0, "read_accepted": 1, "registered_readback": 2}),
)

RESET = _group(
    "G-CDP-RESET",
    _point("local_clear", "CP-CDP-RESET-LOCAL", ("SC-CDP-RESET-LOCAL",),
           {"quiet": 0, "pending_work": 1}),
    _point("sweep_control_row", "CP-CDP-RESET-LOCAL", ("SC-CDP-RESET-SWEEP",),
           _numbered("row", 64)),
    _point("sweep_zero_write_row", "CP-CDP-RESET-LOCAL", ("SC-CDP-RESET-SWEEP",),
           _numbered("row", 64)),
    _point("sweep_exit", "CP-CDP-RESET-LOCAL", ("SC-CDP-RESET-SWEEP",),
           {"last_write_and_exit": 0, "hold_skips_actual_write": 1}),
    _point("functional_recovery", "CP-CDP-RESET-LOCAL",
           ("SC-CDP-RESET-READ-RESUME", "SC-CDP-FILTER-QUERY-SWEEP"),
           {"request_blocked_on_final_write": 0, "first_actual_read_after_final_write": 1,
            "first_read_consumed": 2}),
)

GROUPS = (INGRESS, DETECT, VPN, FILTER, TRANSLATE, L2, SRAM, RESET)

# OPEN checkpoints have no bin hit path until the stated observation or source is
# available. The adjacent active scenarios describe model-local observations.
CHECKPOINT_GAPS = {
    "CP-CDP-INGRESS-DOMAIN": ("SC-CDP-INGRESS-DOMAIN", "OPEN-INGRESS"),
    "CP-CDP-ENCODING": ("SC-CDP-ENCODING", "OPEN-ENCODING"),
    "CP-CDP-PEER-TIMING": ("SC-CDP-PEER-TIMING", "OPEN-PROTOCOL"),
    "CP-CDP-RESET-EPOCH": ("SC-CDP-RESET-EPOCH", "OPEN-RESET"),
    "CP-CDP-DFT-DOMAIN": ("SC-CDP-DFT-DOMAIN", "OPEN-DFT"),
}


class CDPCoverage:
    """Manual coverage for the monitor's effective-edge and settled snapshots.

    Call edge methods once per rising edge for each applicable channel or lane.
    Pass actual write/dequeue enables from before the edge and state transitions
    from after it. Match identities in the monitor's observed-event ledger before
    forwarding delayed events. Call reset_history at observed reset assertion.
    """

    def __init__(self, *, capture=True, prefix="cdp_prefetcher", defer=False):
        self._pending_samples = [] if defer else None
        self.allowed_points = None
        self.groups = {
            definition.name: definition.instantiate(
                f"{prefix}.{definition.name}", capture=capture
            )
            for definition in GROUPS
        }
        self._fields = {
            definition.name: dict.fromkeys(point.name for point in definition.points)
            for definition in GROUPS
        }
        self.reset_history()

    def reset_history(self):
        """Keep counters across reset and clear only local correlation history."""
        self._partial_lanes = set()
        self._last_query = None
        self._last_was_refresh = False
        self._stalled_l2 = set()
        self._sweep_last_write = False
        self._sweep_held_row = False
        self._sweep_probe = None
        self._recovery_query = None

    def _sample(self, definition, **fields):
        # Toffee extracts each point's field. None matches none of these bins.
        defaults = self._fields[definition.name]
        unknown = fields.keys() - defaults.keys()
        if unknown:
            raise ValueError(f"{definition.name}: unknown coverage fields {sorted(unknown)}")
        if self.allowed_points is not None:
            fields = {point: value for point, value in fields.items() if point in self.allowed_points}
        if not fields or all(value is None for value in fields.values()):
            return
        sample = defaults | fields
        if self._pending_samples is None:
            self.groups[definition.name].sample(sample)
        else:
            self._pending_samples.append((definition.name, sample))

    def publish_checked(self):
        """Commit this case's samples after its checks and completion have passed."""
        if self._pending_samples is not None:
            for name, sample in self._pending_samples:
                self.groups[name].sample(sample)
            self._pending_samples.clear()

    def detect_ingress_edge(
        self, *, lane, offered, enabled, eligible=None, free_before=None,
        write_mask=None, committed=None, popped=None, popped_half=None,
        used_after=None
    ):
        """Sample one lane's valid-only attempt and separately observed dequeue.

        The mask is the observed per-half write mask. Committed is the logical
        advance of the enqueue pointer, excluding flush. The monitor supplies
        the half of the previously committed identity currently being consumed.
        """
        if popped is True and popped_half in (0, 1):
            self._sample(INGRESS, detect_consumption=popped_half)
            if enabled is False:
                self._sample(INGRESS, detect_consumption=2)
            if lane in self._partial_lanes and used_after == 0:
                self._sample(INGRESS, detect_consumption=3)
                self._partial_lanes.discard(lane)
        if offered is not True:
            return
        gate = None
        if enabled is True and eligible is True:
            gate = 0
        elif committed == 0 and write_mask == 0:
            if enabled is False:
                gate = 2
            elif enabled is True and eligible is False:
                gate = 1
        self._sample(INGRESS, lane=lane, detect_gate=gate)
        if enabled is not True or eligible is not True or popped is None:
            return
        if (free_before, write_mask, committed) == (0, 0, 0):
            self._sample(INGRESS, detect_capacity_outcome=int(popped))
        elif (free_before, write_mask, committed) == (1, 0b01, 0):
            self._sample(INGRESS, detect_capacity_outcome=2)
            self._partial_lanes.add(lane)
        elif (free_before, write_mask, committed) == (2, 0b11, 2):
            self._sample(INGRESS, detect_capacity_outcome=3)

    def training_ingress_edge(self, *, vpn, filtering):
        """Sample both FIFOs on one edge.

        Each observation is (top valid, pre-edge occupancy, do_enq, do_deq), or
        None for an unavailable channel. The checker separately verifies the
        identity and fields at the consumer against the committed FIFO history.
        """
        for branch, observation in enumerate((vpn, filtering)):
            if observation is None:
                continue
            offered, used, enqueued, dequeued = observation
            if offered is not True or None in (used, enqueued, dequeued):
                continue
            if used == 0 and enqueued and not dequeued:
                state = 0
            elif 0 < used < 8 and enqueued and dequeued:
                state = 1
            elif used == 8 and not enqueued:
                state = 2 + int(dequeued)
            else:
                continue
            self._sample(INGRESS, training_queue_outcome=4 * branch + state)
        if all(observation is not None and observation[2] is True
               for observation in (vpn, filtering)):
            self._sample(INGRESS, both_training_enqueues=1)

    def detect_slot_edge(self, *, slot, half_identity, s3_candidate_valid):
        """At s3, use a traceable n-stage half identity and this slot's valid."""
        if half_identity is not None and s3_candidate_valid is not None:
            self._sample(DETECT, slot_candidate=2 * slot + int(s3_candidate_valid))

    def degree_queue_edge(
        self, *, candidate_valid, free_before, write_mask, committed, dequeued
    ):
        """Observe s3 against the three physical writes and pointer advance."""
        if candidate_valid is not True or dequeued is None:
            return
        observation = (free_before, write_mask, committed)
        if observation == (0, 0, 0):
            self._sample(DETECT, degree_capacity_outcome=int(dequeued))
        elif observation == (1, 0b001, 0):
            self._sample(DETECT, degree_capacity_outcome=2)
        elif observation == (2, 0b011, 0):
            self._sample(DETECT, degree_capacity_outcome=3)
        elif free_before is not None and free_before >= 3 and observation[1:] == (0b111, 3):
            self._sample(DETECT, degree_capacity_outcome=4)

    def degree_arb_edge(
        self, *, valid_mask, dequeue_mask, send_valid, winner, branch=None,
        committed_identity=None, prior_slot_identity=None
    ):
        """Record actual RR travel to SentUnit with the committed head identity."""
        if valid_mask is None or dequeue_mask is None or send_valid is None:
            return
        if valid_mask == 0 and dequeue_mask == 0 and not send_valid:
            self._sample(DETECT, degree_arbitration=0)
        elif (winner is not None and send_valid and committed_identity is not None
              and dequeue_mask == 1 << winner and valid_mask & dequeue_mask):
            contenders = valid_mask.bit_count()
            state = {1: 1, 2: 2, 3: 2, 4: 3}[contenders]
            self._sample(DETECT, degree_arbitration=state, degree_branch=branch)
            if prior_slot_identity is not None and prior_slot_identity != committed_identity:
                self._sample(DETECT, degree_arbitration=4)

    def vpn_training_edge(
        self, *, head_key, inflight_keys, dequeued, recent_key=None,
        proposal_valid=None, matched_main=None, matched_sub=None
    ):
        """Keys are observed (main index, folded tag) tuples from valid stages.

        recent_key identifies a same-key transaction seen leaving the conflict
        window. The proposal matches refer to its own earlier valid table lookup.
        """
        if head_key is not None and inflight_keys is not None:
            if head_key in inflight_keys and dequeued is False:
                self._sample(VPN, training_conflict=0)
            elif dequeued is True and head_key not in inflight_keys:
                if any(key[0] == head_key[0] for key in inflight_keys):
                    self._sample(VPN, training_conflict=1)
                if recent_key == head_key:
                    self._sample(VPN, training_conflict=2)
        if proposal_valid is True and None not in (matched_main, matched_sub):
            state = 2 if matched_main and matched_sub else int(matched_main)
            self._sample(VPN, training_proposal=state)

    def vpn_table_edge(self, *, train_proposed, ordinary_write, refresh_write):
        """Compare write controls on this edge and retain previous refresh history."""
        if refresh_write is True and train_proposed is True and ordinary_write is False:
            self._sample(VPN, table_update=1)
        if ordinary_write is True:
            self._sample(VPN, table_update=0)
            if self._last_was_refresh:
                self._sample(VPN, table_update=2)
        if refresh_write is True:
            self._last_was_refresh = True
        elif ordinary_write is True or refresh_write is None or ordinary_write is None:
            self._last_was_refresh = False

    def vpn_lookup_settled(self, *, port, consumer_identity, main_word, sub_word):
        """Sample the stable read feeding a valid detection or training stage."""
        if None not in (consumer_identity, main_word, sub_word):
            self._sample(VPN, stable_lookup=port)

    def filter_training_edge(
        self, *, task_valid, evict, hit, used, count_before, train_fire, bank_write_mask
    ):
        """Use the active S3 task and independently observed array write strobes.

        bank_write_mask contains one bit per bank that actually wrote, after
        mode/hold gating. count_before is from the actual selected valid way and
        offset. The checker compares the written word and subsequent readback.
        """
        if task_valid is not True or None in (evict, hit, train_fire, bank_write_mask):
            return
        if not hit and not evict and not train_fire and bank_write_mask == 0:
            self._sample(FILTER, training_access=0)
        elif train_fire and bank_write_mask == 0b111:
            self._sample(FILTER, training_access=2 + int(evict) if hit else 1)
            if hit and count_before in range(4) and used is not None:
                self._sample(FILTER, count_update=4 * int(not used) + count_before)

    def filter_query_edge(
        self, *, edge, valids, readies, shared_valid, shared_ready, group_index,
        response_valid, consumption_mask, routed_owner, train_write_valid,
        sweep_active, bank_readies, train_identity=None, reset=False
    ):
        """Resolve previous accept before recording the current arbiter outcome.

        Branches 0/1 are training/send. consumption_mask is their actual pipeline
        capture enables, independent of today's chosen. The monitor passes the
        registered routed owner, not the current arbiter selection. Call on every
        rising edge, including idle or blocked edges. The checker owns payload,
        masking and duplicate/unmatched response assertions.
        """
        if reset:
            self._last_query = None
            return
        prior = self._last_query
        prior_due = prior is not None and prior[0] + 1 == edge
        consumed = None
        if prior_due and response_valid is True and routed_owner == prior[1]:
            if consumption_mask == 1 << routed_owner:
                consumed = routed_owner
                self._sample(FILTER, query_consume=consumed)

        self._last_query = None
        if valids is None or readies is None or None in (*valids, *readies):
            return
        fires = [branch for branch in (TRAIN, SEND) if valids[branch] and readies[branch]]
        if shared_valid is True and shared_ready is True and len(fires) == 1:
            owner = fires[0]
            self._sample(FILTER, query_accept=owner + 2 * int(all(valids)))
            self._last_query = (edge, owner, group_index, consumed)
        elif (shared_ready is False and not fires and any(valids)
              and train_write_valid is not None and sweep_active is not None):
            if not sweep_active and train_write_valid:
                if consumed is not None:
                    self._sample(FILTER, query_block_and_return=2)
                elif not prior_due and response_valid is False and consumption_mask == 0:
                    self._sample(FILTER, query_block_and_return=1)
            elif (sweep_active and not train_write_valid
                  and bank_readies is not None and bank_readies[0] is False
                  and all(ready is True for ready in bank_readies[1:])):
                self._sample(FILTER, query_block_and_return=3)
        elif not any(valids) and shared_valid is False:
            if consumed is not None:
                self._sample(FILTER, query_block_and_return=4)
            elif not prior_due and response_valid is False and consumption_mask == 0:
                self._sample(FILTER, query_block_and_return=0)

        if consumed is not None:
            earlier_consumer = prior[3]
            if earlier_consumer is not None and earlier_consumer != consumed:
                self._sample(FILTER, query_consume=3 if earlier_consumer == SEND else 2)

        self._sample_reset_query(
            edge=edge, offered=(valids[TRAIN], train_identity, group_index),
            accepted=self._last_query, consumed=consumed,
        )

    def send_allocation_edge(
        self, *, offered_line, live_lines, allocated_slots, released_slots, reused_slot
    ):
        """Track allocation by virtual line, using actual slot transitions.

        live_lines maps occupied physical slots to pre-edge virtual line keys.
        allocated_slots identifies slots that actually acquired the offered
        virtual line. Use an empty sequence for an observed lack of allocation
        and None for missing state. released_slots records actual retirements.
        """
        if None in (offered_line, live_lines, allocated_slots, released_slots):
            return
        if len(allocated_slots) == 1:
            allocated_slot = allocated_slots[0]
            same_page = any(line >> 6 == offered_line >> 6 for line in live_lines.values())
            if offered_line not in live_lines.values():
                self._sample(TRANSLATE, allocation=2 if same_page else 0)
            if reused_slot is True:
                self._sample(TRANSLATE, allocation=5)
            if allocated_slot == 15 and len(live_lines) == 15:
                self._sample(TRANSLATE, allocation=6)
        elif not allocated_slots:
            if offered_line in live_lines.values() and len(live_lines) < 16:
                self._sample(TRANSLATE, allocation=1)
            elif len(live_lines) == 16 and offered_line not in live_lines.values():
                self._sample(TRANSLATE, allocation=4 if released_slots else 3)

    def tlb_request_edge(
        self, *, valid, ready, stall_edges, reloaded, retry_armed, offer_identity
    ):
        """Observe the public request edge with prior stalls for the same offer.

        offer_identity is the observed pending page/attempt in the monitor.
        reloaded reflects a real next entry capture on this accepting edge.
        """
        if valid is not True or ready is None or offer_identity is None:
            return
        if not ready:
            self._sample(TRANSLATE, request_accept=0)
        elif stall_edges is not None:
            self._sample(TRANSLATE, request_accept=1 + min(stall_edges, 2))
        if ready and reloaded is True:
            self._sample(TRANSLATE, request_accept=4)
        if retry_armed is True:
            self._sample(TRANSLATE, retry_progress=4 if ready else 3)

    def tlb_retry_timer_edge(self, *, identity, retry_enabled, timer, eligible):
        """Observe both sides of the retry eligibility threshold on a live row."""
        if identity is not None and retry_enabled is True:
            if timer == 9 and eligible is False:
                self._sample(TRANSLATE, retry_progress=1)
            elif timer == 10 and eligible is True:
                self._sample(TRANSLATE, retry_progress=2)

    def tlb_response_effect(
        self, *, accepted_attempt, response_valid, miss, flags, pbmt, pmp,
        prior_pmp, translated, released, retry_enabled_after
    ):
        """Join the real n accept, n+1 response and matching entry effect.

        accepted_attempt is (accepted request identity, observed retry status).
        flags holds gpf/pf/af and pmp holds ld/mmio at the actual consume edge.
        Capture miss effects on the miss consume edge and clean/fault effects
        with the applicable PMP and post-edge entry transition; compare the
        physical line and cancellation obligations separately.
        """
        if accepted_attempt is None or response_valid is not True or miss is None:
            return
        identity, retry = accepted_attempt
        if identity is None or retry is None:
            return
        if miss:
            if not retry and retry_enabled_after is True and released is False:
                self._sample(TRANSLATE, retry_progress=0)
            elif retry and released is True and translated is False:
                self._sample(TRANSLATE, retry_progress=5)
            return
        if None in (flags, pbmt, pmp, translated, released) or None in (*flags, *pmp):
            return
        if pbmt not in (0, 1, 2):
            return
        blockers = (*flags, pbmt == 1, pbmt == 2, *pmp)
        if not any(blockers) and translated and not released:
            self._sample(TRANSLATE, response_and_effect=0)
            if retry:
                self._sample(TRANSLATE, retry_progress=6)
        elif sum(blockers) == 1 and released and not translated:
            self._sample(TRANSLATE, response_and_effect=1 + blockers.index(True))
        if not any(flags) and pbmt == 0 and prior_pmp is not None and None not in prior_pmp:
            if not any(prior_pmp) and sum(pmp) == 1 and released and not translated:
                self._sample(TRANSLATE, pmp_phase_change=0)
            elif sum(prior_pmp) == 1 and not any(pmp) and translated and not released:
                self._sample(TRANSLATE, pmp_phase_change=1)

    def tlb_translated_pair(self, *, first, second):
        """Compare two observed live translated identities for relation coverage.

        Each record contains (identity, virtual_line, actual_physical_line).
        For the same-page bin the monitor provides entries joined to the same
        response, retaining their distinct offsets. Cross-page bins join two
        separately accepted pages in the same test history.
        """
        if first is None or second is None or None in (*first, *second) or first[0] == second[0]:
            return
        _, va_first, pa_first = first
        _, va_second, pa_second = second
        if va_first >> 6 == va_second >> 6 and va_first != va_second and pa_first != pa_second:
            self._sample(TRANSLATE, translation_identity=0)
        if abs((va_first >> 6) - (va_second >> 6)) == 1:
            self._sample(TRANSLATE, translation_identity=1)
        if va_first != va_second and pa_first == pa_second:
            self._sample(TRANSLATE, translation_identity=2)

    def l2_result_edge(
        self, *, identity, result_valid, filter_hit, count, valid, ready, released,
        recontending_identity=None
    ):
        """Sample L2 handoff and the real table-derived result-stage retirement.

        recontending_identity is the identity of a new actual filter query fire
        from SentUnit, supplied on that edge even when there is no L2 result.
        """
        if recontending_identity is not None and recontending_identity in self._stalled_l2:
            self._sample(L2, result_handshake=5)
            self._stalled_l2.remove(recontending_identity)
        if (result_valid is not True or identity is None
                or None in (filter_hit, valid, ready, released)):
            return
        if valid and ready:
            if not filter_hit or count == 2:
                self._sample(L2, result_handshake=int(filter_hit))
        elif not valid and released and filter_hit and count == 3:
            self._sample(L2, result_handshake=2 + int(ready))
        elif valid and not ready and not released:
            self._sample(L2, result_handshake=4)
            self._stalled_l2.add(identity)
        if released:
            self._stalled_l2.discard(identity)

    def sram_mbist_write_edge(
        self, *, bank, ack, write_enable, selected, hold, requested_mask,
        actual_mask, actual_addr, addr, addr_rd, sweeping
    ):
        """At the write edge observe the real model-array word selection and mask."""
        if (ack is not True or write_enable is not True or sweeping is not False
                or None in (selected, hold, actual_mask, requested_mask)):
            return
        state = None
        if not selected and not hold and requested_mask and actual_mask == 0:
            state = 3
        elif selected and hold and requested_mask and actual_mask == 0:
            state = 4
        elif selected and not hold and actual_mask == requested_mask:
            if actual_mask == 0b1111:
                state = 0
            elif actual_mask.bit_count() == 1:
                state = 1
            elif actual_mask in (0b0101, 0b1010):
                state = 2
        if state is not None:
            self._sample(SRAM, mbist_write=5 * bank + state)
        if actual_mask and None not in (actual_addr, addr, addr_rd):
            if addr & 0x3f != addr_rd & 0x3f and actual_addr == addr_rd & 0x3f:
                self._sample(SRAM, mbist_address_selection=1)

    def sram_readback_settled(self, *, bank, read_edge, edge, address, mbist, data):
        """Call after edge n+1 using the actual read at n and selected rdata.

        The monitor links the read to RW0 enable in the proper mode. data is the
        captured full word. The independent bank/row/way ledger owns comparison.
        """
        if edge != read_edge + 1 or None in (address, mbist, data):
            return
        if mbist:
            row = 0 if address == 0 else 1 if address == 63 else 2
            self._sample(SRAM, mbist_readback_bank=bank, mbist_readback_row=row)
        else:
            self._sample(SRAM, functional_access=2)

    def sram_functional_edge(
        self, *, ack, sweeping, read_valid, read_ready, write_valid, write_mask
    ):
        """Capture isolated functional read fire or actual single-port contention."""
        if ack is not False or sweeping is not False or read_valid is not True:
            return
        if read_ready is True:
            self._sample(SRAM, functional_access=1)
        elif read_ready is False and write_valid is True and write_mask:
            self._sample(SRAM, functional_access=0)

    def reset_clear_edge(self, *, reset, valid_before, valid_after):
        """Use observed local validity vectors across assertion and settling."""
        if reset is True and valid_before is not None and valid_after == 0:
            self._sample(RESET, local_clear=int(bool(valid_before)))

    def sram_sweep_edge(
        self, *, active, active_after, row, ack, hold, array_write_mask,
        actual_addr, actual_data, train_query_valid, shared_ready, query_group,
        train_identity=None
    ):
        """Separate metadata control, actual zero write and next functional read.

        Read controls before the edge and active_after after the edge settles.
        The monitor calls filter_query_edge for this edge before sram_sweep_edge
        to correlate the final blocked attempt with the first post-sweep read.
        """
        if active is not True or ack is not False or row is None:
            return
        self._sample(RESET, sweep_control_row=row)
        zero_write = (
            hold is False and array_write_mask == 0b1111
            and actual_addr == row and actual_data == 0
        )
        if zero_write:
            self._sample(RESET, sweep_zero_write_row=row)
        elif hold is True and array_write_mask == 0:
            self._sweep_held_row = True
        if row != 63 or active_after is not False:
            return
        if zero_write:
            self._sample(RESET, sweep_exit=0)
            self._sweep_last_write = True
            if (train_query_valid is True and shared_ready is False
                    and None not in (train_identity, query_group)):
                self._sample(RESET, functional_recovery=0)
                self._sweep_probe = (train_identity, query_group)
        if self._sweep_held_row:
            self._sample(RESET, sweep_exit=1)
            self._sweep_held_row = False

    def _sample_reset_query(self, *, edge, offered, accepted, consumed):
        if self._recovery_query is not None and self._recovery_query + 1 == edge:
            if consumed == TRAIN:
                self._sample(RESET, functional_recovery=2)
            self._recovery_query = None
        if self._sweep_last_write and accepted is not None:
            self._sweep_last_write = False
            if (accepted[1] == TRAIN and self._sweep_probe is not None
                    and offered == (True, *self._sweep_probe)):
                self._sample(RESET, functional_recovery=1)
                self._recovery_query = edge
        elif self._sweep_probe is not None and offered != (True, *self._sweep_probe):
            self._sweep_probe = None
