"""Formal functional-coverage sampling for PTWFilter_1.

Sampling runs in the same consumption path that compares the immutable DUT
snapshot with the independent model (``OracleHarness.step``).  Bins derived
from DUT ports use the actual sampled snapshot; classification bins use the
independent model state and driven inputs captured before the edge update.
The sampler never drives pins, advances clocks or computes expected values.
"""

from suites.memblock.mmu.testbenches.ptwfilter_dtlb.env.ucagent.oracle import (
    GROUP_LANES,
    GROUP_OF_LANE,
    INDEX_GROUP,
    PARTITION,
    _match,
)

NA = "not_applicable"

PARTITION_BIN = {
    0: "A_lane0",
    1: "A_lane1",
    2: "A_lane2",
    3: "A_lane3",
    4: "B_lane0",
    5: "B_lane1",
    6: "C_lane0",
    7: "C_lane1",
    8: "C_lane2",
}

_EVENT_SOURCES = (
    ("sfence_valid", "sfence"),
    ("satp_changed", "satp_changed"),
    ("vsatp_changed", "vsatp_changed"),
    ("hgatp_changed", "hgatp_changed"),
    ("priv_virt_changed", "priv_virt_changed"),
)

_FAULT_FIELDS = ("s1_pf", "s1_af", "s2_gpf", "s2_gaf")


def _partition_state(slots, group, lane):
    base, size = PARTITION[lane]
    occupied = sum(
        1 for index in range(base, base + size) if slots[group][index] is not None
    )
    if occupied == 0:
        return "empty"
    if occupied == size:
        return "full"
    return "partial"


def _reply_key(reply):
    mode = reply["s2xlate"]
    if mode == 2:
        vpn = reply["s2_entry_tag"] & ((1 << 38) - 1)
    else:
        vpn = ((reply["s1_entry_tag"] << 3) | reply["s1_addr_low"]) & ((1 << 38) - 1)
    return (vpn, mode)


def _reply_has_fault(reply):
    return int(any(reply.get(name, 0) for name in _FAULT_FIELDS))


def _mode3_shorten(reply):
    s1n = reply["s1_entry_n"]
    s2n = reply["s2_entry_n"]
    s1_lvl_nz = reply["s1_entry_level"] != 0
    s2_lvl_nz = reply["s2_entry_level"] != 0
    return bool((s1n and s2_lvl_nz) or (s2n and s1_lvl_nz) or (s1n and s2n))


def _reply_prefix_matches(reply, vpn, level):
    if reply["s2xlate"] == 2:
        tag = reply["s2_entry_tag"]
        m3 = ((tag >> 27) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        m2 = ((tag >> 18) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        m1 = ((tag >> 9) & 0x1FF) == ((vpn >> 9) & 0x1FF)
    else:
        tag = reply["s1_entry_tag"]
        m3 = ((tag >> 24) & 0x7FF) == ((vpn >> 27) & 0x7FF)
        m2 = ((tag >> 15) & 0x1FF) == ((vpn >> 18) & 0x1FF)
        m1 = ((tag >> 6) & 0x1FF) == ((vpn >> 9) & 0x1FF)
    if level == 3:
        return m3
    if level == 2:
        return m3 and m2
    if level == 1:
        return m3 and m2 and m1
    return m3 and m2 and m1


class FormalSampler:
    """Classify pre-edge observations and feed the formal coverage groups."""

    def __init__(self, coverage):
        self.cov = coverage
        self.reset_state()

    def reset_state(self):
        self.prev_walk_waiting = False
        self.prev_candidate = None
        self.wait_start_cycle = None
        self.prev_ctx_ids = None
        self.prev_event = False
        self.prev_flush_now = False
        self.prev_fill_valid = False
        self.prev_fill_info = None
        self.prev_r1_window = False
        self.prev_capture_suppressed = False
        self.prev_hint_meta = []
        self.prev_other_lanes_only = False
        self.cleared_with_history = False
        self.cleared_keys = set()
        self.last_event_cycle = None
        self.handshakes_since_reset = 0
        self.release_pending_groups = None

    def sample(self, snapshot, inputs, exp, model):
        cov = self.cov
        if cov is None:
            return
        ctx = inputs.ctx
        slots = model.slots
        matches = model._match_indices(ctx)
        allocs, hint_out, hint_meaning, lane_res = model._compute_allocations(inputs)
        req_by_lane = {r.lane: r for r in inputs.submits}
        total_slots = sum(
            1 for g in ("A", "B", "C") for s in slots[g] if s is not None
        )
        total_matches = sum(len(v) for v in matches.values())

        # ---- request hint outputs from the previous edge ----
        for lane, outcome in self.prev_hint_meta:
            if outcome:
                cov.sample_send_alloc(
                    hint_req_outcome=outcome, hint_req_lane=f"ch{lane}"
                )
        if self.prev_other_lanes_only:
            cov.sample_send_alloc(hint_req_outcome="no_hint_other_lane")

        new_hint_meta = []
        if inputs.submits:
            for lane in (0, 1, 2):
                if lane not in req_by_lane:
                    continue
                lr = lane_res[lane]
                if lr["full"]:
                    outcome = "full"
                elif lr["enqvalid"]:
                    outcome = "alloc_id"
                elif lr["id_meaning"]:
                    outcome = "match_id"
                else:
                    outcome = None
                if outcome:
                    new_hint_meta.append((lane, outcome))
            new_other_only = all(r.lane >= 3 for r in inputs.submits)
        else:
            new_other_only = False

        # ---- release of slots hit by the previous r+1 fill ----
        if self.prev_fill_info is not None and self.prev_fill_info["valid"]:
            released = True
            for group, _idx, vpn, mode in self.prev_fill_info["keys"]:
                if any(
                    s is not None and s.vpn == vpn and s.mode == mode
                    for s in slots[group]
                ):
                    released = False
                    break
            if released:
                state = (
                    "single_slot_released"
                    if self.prev_fill_info["count"] == 1
                    else "multi_slots_released"
                )
                cov.sample_fill_broadcast(release_state=state)
                self.release_pending_groups = set(self.prev_fill_info["groups"])
        if self.release_pending_groups is not None and allocs:
            if any(group in self.release_pending_groups for group, _l, _i, _r in allocs):
                cov.sample_fill_broadcast(release_state="reallocated_after_release")
                self.release_pending_groups = None

        # ---- entry allocation / request hint classification ----
        same_group_alloc_counts = {}
        for group, _lane, _idx, _req in allocs:
            same_group_alloc_counts[group] = (
                same_group_alloc_counts.get(group, 0) + 1
            )
        for lane in sorted(req_by_lane):
            req = req_by_lane[lane]
            group = GROUP_OF_LANE[lane]
            existing_idx = model._find_slot(group, req.vpn, req.mode)
            overlap = bool(
                model.ptw_resp_valid
                and model.reg_reply is not None
                and _match(
                    model.reg_reply,
                    req.vpn,
                    req.mode,
                    ctx.satp_asid,
                    ctx.vsatp_asid,
                    ctx.hgatp_vmid,
                )
            )
            lower = None
            for other_lane in GROUP_LANES[group]:
                if other_lane == lane:
                    break
                other = req_by_lane.get(other_lane)
                if other is not None and other.vpn == req.vpn and other.mode == req.mode:
                    lower = other_lane
                    break
            lr = lane_res[lane]
            allocated = bool(lr["enqvalid"])
            result = NA
            if lower is not None:
                result = (
                    "same_tick_low_lane_full_suppress"
                    if model._partition_full(group, lower)
                    else "same_tick_low_lane_suppress"
                )
            elif overlap:
                result = "return_overlap_blocked"
            elif existing_idx is not None:
                result = "same_group_duplicate"
            elif allocated:
                other_group_same = any(
                    other.lane != lane
                    and GROUP_OF_LANE[other.lane] != group
                    and other.vpn == req.vpn
                    and other.mode == req.mode
                    for other in inputs.submits
                )
                if other_group_same:
                    result = "cross_group_same_key"
                elif same_group_alloc_counts.get(group, 0) > 1:
                    result = "parallel_multi_partition_write"
                else:
                    result = "new_slot"
            cov.sample_send_alloc(
                alloc_partition=PARTITION_BIN[lane],
                alloc_result=result,
                slot_number=lr["enqidx"] if allocated else -1,
                get_gpa=req.get_gpa if allocated else -1,
                from_hw_prefetch=req.from_hw_prefetch if allocated else -1,
            )

        # ---- walk candidate / handshake / wait ----
        cand_groups = []
        for group in ("A", "B", "C"):
            for slot in slots[group]:
                if slot is not None and not slot.sent:
                    cand_groups.append(group)
                    break
        contention = len(cand_groups)
        contention_label = {
            1: "single_group",
            2: "two_groups",
            3: "three_groups",
        }.get(contention, NA)
        walk_valid = exp.walk.valid
        cur_candidate = (
            (exp.walk.group, exp.walk.idx) if exp.walk.valid else None
        )
        accept_now = bool(walk_valid and inputs.walk_ready)
        wait_now = bool(walk_valid and not inputs.walk_ready)

        if accept_now and exp.walk.group is not None:
            group = exp.walk.group
            idx = exp.walk.idx
            skipped = any(
                slots[group][i] is not None and slots[group][i].sent
                for i in range(idx)
            )
            rr_label = NA
            if contention == 3:
                rr_label = (
                    "reset_first_b_c_a"
                    if self.handshakes_since_reset == 0
                    else "continuous_rotation"
                )
            cov.sample_send_issue(
                winner_group=group,
                contention=contention_label,
                intra_group_order=(
                    "sent_slot_skipped" if skipped else "lowest_unsent_slot"
                ),
                rr_order=rr_label,
                handshake_accept="accepted",
            )
            if contention == 3 and self.handshakes_since_reset == 0:
                cov.sample_clear_event_effect(rr_history="reset_restores_b_c_a")
            if self.cleared_with_history:
                if contention == 3:
                    cov.sample_clear_event_effect(rr_history="preserved_after_clear")
                cov.sample_clear_event_effect(post_clear="new_key_issued")

        # wait classification
        if (
            not walk_valid
            and not inputs.submits
            and total_slots == 0
            and not inputs.walk_ready
        ):
            cov.sample_wait(wait_kind="empty", occupancy="empty")

        for lane in sorted(req_by_lane):
            req = req_by_lane[lane]
            group = GROUP_OF_LANE[lane]
            occupancy = _partition_state(slots, group, lane)
            lr = lane_res[lane]
            existing_idx = model._find_slot(group, req.vpn, req.mode)
            overlap = bool(
                model.ptw_resp_valid
                and model.reg_reply is not None
                and _match(
                    model.reg_reply,
                    req.vpn,
                    req.mode,
                    ctx.satp_asid,
                    ctx.vsatp_asid,
                    ctx.hgatp_vmid,
                )
            )
            new_event = NA
            wait_kind = NA
            if lr["enqvalid"]:
                if self.prev_walk_waiting and self.prev_candidate is not None:
                    prev_group, prev_idx = self.prev_candidate
                    if group == prev_group and lr["enqidx"] < prev_idx:
                        new_event = "reselect_lower_slot"
                        wait_kind = "reselect"
                    else:
                        new_event = "new_alloc"
                else:
                    new_event = "new_alloc"
            elif existing_idx is not None and not overlap:
                new_event = "dup_merge"
            elif lr["full"] and model._partition_full(group, lane):
                new_event = "full_reject"
                wait_kind = "full"
            cov.sample_wait(
                wait_kind=wait_kind,
                occupancy=occupancy,
                new_key_event=new_event,
            )

        if wait_now and exp.walk.group is not None:
            cand_lane = None
            for lane, (_base, _size) in PARTITION.items():
                if GROUP_OF_LANE[lane] == exp.walk.group:
                    base, size = PARTITION[lane]
                    if base <= exp.walk.idx < base + size:
                        cand_lane = lane
                        break
            cand_occ = (
                _partition_state(slots, exp.walk.group, cand_lane)
                if cand_lane is not None
                else NA
            )
            cov.sample_wait(
                wait_kind="continuous_wait",
                occupancy=cand_occ,
                backpressure="valid_ready_low",
            )
            if (
                self.prev_walk_waiting
                and self.prev_candidate == cur_candidate
            ):
                cov.sample_wait(backpressure="candidate_set_unchanged")
            if (
                self.prev_walk_waiting
                and self.prev_candidate is not None
                and self.prev_candidate != cur_candidate
            ):
                prev_group, prev_idx = self.prev_candidate
                cur_slot = slots[exp.walk.group][exp.walk.idx]
                wait_start = self.wait_start_cycle or 0
                if slots[prev_group][prev_idx] is None:
                    cause = "old_slot_released"
                elif (
                    cur_slot is not None
                    and cur_slot.alloc_cycle >= wait_start
                    and exp.walk.group != prev_group
                ):
                    cause = "other_group_arrived"
                elif (
                    cur_slot is not None
                    and cur_slot.alloc_cycle >= wait_start
                    and exp.walk.group == prev_group
                    and exp.walk.idx < prev_idx
                ):
                    cause = "new_lower_slot"
                else:
                    cause = NA
                cov.sample_wait(wait_kind="reselect", reselect_cause=cause)

        if accept_now and exp.walk.group is not None and self.wait_start_cycle is not None:
            slot = slots[exp.walk.group][exp.walk.idx]
            recover = (
                "new_key_accepted"
                if slot is not None and slot.alloc_cycle > self.wait_start_cycle
                else "existing_key_accepted"
            )
            if self.prev_walk_waiting:
                cov.sample_wait(
                    backpressure="wait_then_accept",
                    recover_emit=recover,
                )
            else:
                cov.sample_wait(recover_emit=recover)

        if wait_now and self.wait_start_cycle is None:
            self.wait_start_cycle = snapshot.cycle
        if not wait_now and not accept_now and not walk_valid:
            self.wait_start_cycle = None

        # ---- reply / fill window ----
        r1_window = bool(model.ptw_resp_valid and model.reg_reply is not None)
        if r1_window:
            reply = model.reg_reply
            mode = reply["s2xlate"]
            fault = _reply_has_fault(reply)
            if mode == 0:
                resp_level = reply["s1_entry_level"]
            elif mode == 1:
                resp_level = reply["s1_entry_level"]
            elif mode == 2:
                resp_level = reply["s2_entry_level"]
            else:
                resp_level = min(reply["s1_entry_level"], reply["s2_entry_level"])
            global_perm = reply["s1_entry_perm_g"]

            matched_slots = [
                slots[g][i] for g in ("A", "B", "C") for i in matches[g]
            ]
            context_slots = matched_slots or [
                s for g in ("A", "B", "C") for s in slots[g] if s is not None
            ]
            changed = any(
                s.created_satp != ctx.satp_asid
                or s.created_vsatp != ctx.vsatp_asid
                or s.created_vmid != ctx.hgatp_vmid
                for s in context_slots
            )
            if context_slots:
                ident_change = "changed_live" if changed else "stable"
            else:
                ident_change = NA

            if fault:
                response_kind = "fault"
            elif exp.fast.valid != exp.fill_valid:
                response_kind = "fast_slow_diverge"
            elif exp.fill_valid == 0:
                response_kind = "miss"
            elif total_matches >= 2:
                response_kind = "multi_hit"
            else:
                response_kind = "single_hit"

            mode_mismatch = False
            if exp.fill_valid == 0 and resp_level >= 1:
                for g in ("A", "B", "C"):
                    for s in slots[g]:
                        if s is None or s.mode == mode:
                            continue
                        if _reply_prefix_matches(reply, s.vpn, resp_level):
                            mode_mismatch = True
                            break
                    if mode_mismatch:
                        break
            if mode_mismatch:
                match_path = "mode_mismatch"
            elif exp.fill_valid:
                if ident_change == "changed_live":
                    match_path = "live_ctx_hit"
                elif matched_slots and all(not s.sent for s in matched_slots):
                    match_path = "unsent_slot_hit"
                elif mode == 3 and resp_level == 0 and _mode3_shorten(reply):
                    match_path = "mode3_level0_short"
                elif mode == 0:
                    match_path = "mode0_hit"
                elif mode == 2:
                    match_path = "mode2_hit"
                elif mode in (1, 3):
                    match_path = "mode13_hit"
                else:
                    match_path = NA
            else:
                match_path = NA

            level0_rule = NA
            if resp_level == 0:
                if mode == 0:
                    level0_rule = (
                        "mode0_n_shorten"
                        if reply["s1_entry_n"]
                        else "mode0_valididx"
                    )
                elif mode == 2:
                    level0_rule = (
                        "mode2_n_shorten"
                        if reply["s2_entry_n"]
                        else "mode2_full_page"
                    )
                elif mode == 3:
                    level0_rule = (
                        "mode3_two_stage_shorten"
                        if _mode3_shorten(reply)
                        else "mode3_full_page"
                    )
            cov.sample_fill_match(
                response_kind=response_kind,
                resp_mode=mode,
                resp_level=resp_level,
                global_perm=global_perm,
                ident_change=ident_change,
                match_path=match_path,
                level0_rule=level0_rule,
            )

            hit_class = (
                "miss"
                if total_matches == 0
                else ("single" if total_matches == 1 else "multi")
            )
            getgpa_select = NA
            for g in ("A", "B", "C"):
                idxs = matches[g]
                if not idxs:
                    continue
                gpas = [slots[g][i].gpa for i in idxs]
                lowest = gpas[0]
                if len(idxs) == 1:
                    getgpa_select = f"single_slot_gpa{lowest}"
                elif len(set(gpas)) > 1:
                    getgpa_select = f"mixed_slots_lowest_gpa{lowest}"
                else:
                    getgpa_select = f"multi_slot_lowest_gpa{lowest}"
                break
            hit_groups = [g for g in ("A", "B", "C") if matches[g]]
            prefetch_select = NA
            if hit_groups == ["A"]:
                prefetch_select = "group_a_covers"
            elif hit_groups == ["B"]:
                prefetch_select = "group_b_covers"
            elif hit_groups == ["C"]:
                prefetch_select = "group_c_covers"
            elif set(hit_groups) == {"B", "C"}:
                prefetch_select = "cb_mixed_c_wins"
            elif set(hit_groups) == {"A", "B"}:
                prefetch_select = "ba_mixed_b_wins"
            elif set(hit_groups) == {"A", "B", "C"}:
                prefetch_select = "cba_mixed_c_wins"
            cov.sample_fill_broadcast(
                vector_a=snapshot.fill.vector_a,
                vector_b=snapshot.fill.vector_b,
                vector_c=snapshot.fill.vector_c,
                getgpa_select=getgpa_select,
                prefetch_select=prefetch_select,
                fault_presence=fault,
                hit_class=hit_class,
            )

            # fast hint relation / scope at r+1
            actual_fast = snapshot.hint.fast_valid
            actual_fill = snapshot.fill.valid
            suppressed = (
                model.fast_mask != 0
                and (
                    (model.flush_now and model.fast_valid_reg)
                    or (self.prev_capture_suppressed and not model.fast_valid_reg)
                )
            )
            fast_hint_valid = NA
            if exp.fast.valid:
                fast_hint_valid = "valid_with_match"
            elif model.fast_mask == 0:
                fast_hint_valid = "invalid_no_match"
            fast_hint_key_mode = (
                "mode2_s2_tag" if mode == 2 else "non_mode2_s1_tag_low"
            )
            if suppressed:
                relation = "fast_suppressed_by_clear"
            elif actual_fast and not actual_fill:
                relation = "fast_only"
            elif not actual_fast and actual_fill:
                relation = "slow_only"
            elif actual_fast and actual_fill:
                relation = "agree_hit"
            else:
                relation = "agree_miss"
            if actual_fast and not actual_fill:
                scope = "context_mismatch_fast_still_hit"
            elif actual_fill and not matches["A"] and not actual_fast:
                scope = "b_or_c_hit_no_fast_hint"
            elif actual_fast and matches["A"]:
                scope = "a_slot_fast_hit"
            else:
                scope = NA
            cov.sample_fill_hint(
                fast_hint_valid=fast_hint_valid,
                fast_hint_key_mode=fast_hint_key_mode,
                fast_slow_relation=relation,
                fast_hint_scope=scope,
            )

            if self.prev_r1_window:
                cov.sample_fill_broadcast(
                    continuous_stream="back_to_back_responses"
                )

            self.prev_fill_info = {
                "valid": exp.fill_valid,
                "count": total_matches,
                "groups": [g for g in ("A", "B", "C") if matches[g]],
                "keys": [
                    (g, i, slots[g][i].vpn, slots[g][i].mode)
                    for g in ("A", "B", "C")
                    for i in matches[g]
                ],
            }
        else:
            if (
                self.prev_fill_valid
                and snapshot.fill.valid == 0
                and not (inputs.reply is not None and inputs.reply.valid)
            ):
                cov.sample_fill_broadcast(
                    continuous_stream="response_settled_no_extra"
                )
            self.prev_fill_info = None

        # normal response hint at r+2 (previous edge was an r+1 window)
        if self.prev_r1_window:
            slow_valid = "valid" if snapshot.hint.resp_valid else "invalid"
            replay = snapshot.hint.resp_replay_all if snapshot.hint.resp_valid else -1
            cov.sample_fill_hint(slow_hint_valid=slow_valid, replay_all=replay)

        # ---- clear events / timing / post-clear ----
        cur_ids = (ctx.satp_asid, ctx.vsatp_asid, ctx.hgatp_vmid)
        any_sent = any(
            s is not None and s.sent for g in ("A", "B", "C") for s in slots[g]
        )
        any_pending = any(
            s is not None and not s.sent for g in ("A", "B", "C") for s in slots[g]
        )
        if ctx.has_event:
            for attr, source in _EVENT_SOURCES:
                if getattr(ctx, attr):
                    history = []
                    if any_pending:
                        history.append("pending_not_sent")
                    if any_sent:
                        history.append("already_sent")
                    cov.sample_clear_event_source(source, history)
            cov.sample_clear_event_effect(
                clear_pattern=(
                    "consecutive_events" if self.prev_event else "single_event"
                ),
                clear_timing_phase="event_t_sample",
            )
            self.last_event_cycle = snapshot.cycle
        elif self.prev_ctx_ids is not None and cur_ids != self.prev_ctx_ids:
            cov.sample_clear_event_effect(clear_pattern="id_only_change")

        if (
            not ctx.has_event
            and model.reg1 == 0
            and model.flush_now == 0
            and total_slots > 0
        ):
            cov.sample_clear_event_effect(clear_pattern="quiescent_no_clear")

        if model.flush_now:
            cov.sample_clear_event_effect(clear_timing_phase="clear_at_t_plus_2")
            if self.last_event_cycle is not None and any(
                s is not None and s.alloc_cycle > self.last_event_cycle
                for g in ("A", "B", "C")
                for s in slots[g]
            ):
                cov.sample_clear_event_effect(
                    clear_timing_phase="window_new_alloc_also_cleared"
                )
            if total_slots > 0:
                self.cleared_with_history = True
                for g in ("A", "B", "C"):
                    for s in slots[g]:
                        if s is not None:
                            self.cleared_keys.add((s.vpn, s.mode))
            if any_sent:
                cov.sample_clear_overlap(overlap_case="accepted_request_not_aborted")
            if walk_valid:
                cov.sample_clear_overlap(overlap_case="pre_clear_candidate_visible")
                if inputs.walk_ready:
                    cov.sample_clear_overlap(
                        overlap_case="clear_same_edge_as_handshake"
                    )
            if inputs.reply is not None and inputs.reply.valid:
                cov.sample_clear_overlap(
                    overlap_case="clear_same_edge_as_reply_capture"
                )
                cov.sample_clear_overlap(
                    hint_under_clear="fast_hint_suppressed_capture_edge"
                )
            if model.fast_valid_reg and model.fast_mask != 0:
                cov.sample_clear_overlap(
                    hint_under_clear="fast_hint_suppressed_output_edge"
                )

        if self.prev_flush_now and not walk_valid:
            cov.sample_clear_event_effect(clear_timing_phase="no_candidate_at_t_plus_3")
            cov.sample_clear_overlap(overlap_case="post_clear_candidate_gone")

        if self.cleared_with_history and allocs:
            cov.sample_clear_event_effect(post_clear="new_key_reallocated")
        if r1_window and exp.fill_valid == 0 and self.cleared_keys:
            if _reply_key(model.reg_reply) in self.cleared_keys:
                cov.sample_clear_event_effect(post_clear="old_slot_no_longer_hits")

        # ---- update history for next edge ----
        self.prev_walk_waiting = wait_now
        self.prev_candidate = cur_candidate
        self.prev_ctx_ids = cur_ids
        self.prev_event = bool(ctx.has_event)
        self.prev_flush_now = bool(model.flush_now)
        self.prev_fill_valid = bool(exp.fill_valid)
        self.prev_r1_window = r1_window
        self.prev_capture_suppressed = bool(
            inputs.reply is not None
            and inputs.reply.valid
            and model.flush_now
        )
        self.prev_hint_meta = new_hint_meta
        self.prev_other_lanes_only = new_other_only
        if accept_now:
            self.handshakes_since_reset += 1
