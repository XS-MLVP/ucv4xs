"""Monitor-side transaction coverage sampling for LoadQueueUncache.

The behavior-family coverage groups in coverage.py are sampled here from the
same immutable all-channel CycleSnapshot and checker ledger consumed by the
comparison path (LoadQueueUncacheEnv._consume_transfer).  Every sampled field
is derived from observed DUT pins and the independent transaction/agent ledger
in checker.py; no scenario tag, expected answer or constant is passed in place
of an observation.

Sampling methods:
* sort_filter, alloc_capacity, arb_pipe, resp_route, reset_flush,
  idle_observability and observability are sampled once per observed rising
  edge with fields classified from the current pins plus the independent
  lifecycle/agent ledger;
* rollback is sampled on io_rollback_valid beats using the observed rollback
  payload and the independent rejection batch ledger;
* wake_bypass is sampled per active bypass lane on each beat (or once with the
  valid_zero class when no lane is active), using observed s0/s1/s2 and wakeup
  pins classified against the lifecycle ledger;
* exception_info is sampled on io_exceptionInfo_valid beats using the observed
  payload matched to the original request metadata in the lifecycle ledger.
"""

from __future__ import annotations

from collections import deque
from functools import cmp_to_key
from itertools import combinations, permutations

from checker import request_match_key

_PERMUTATIONS = tuple(permutations((0, 1, 2)))
_PERMUTATION_INDEX = {perm: index for index, perm in enumerate(_PERMUTATIONS)}

_EXCEPTION_BITS = (3, 4, 5, 6, 7, 13, 15, 19, 21, 23)
_EXCEPTION_FIELDS = tuple(f"bits_uop_exceptionVec_{bit}" for bit in _EXCEPTION_BITS)
_EXCEPTION_OUT_FIELDS = tuple(f"bits_exceptionVec_{bit}" for bit in _EXCEPTION_BITS)

_RELEASED_STATES = ("consumed", "completed", "cancelled")
_ACTIVE_STATES = ("offered", "accepted", "responded", "consumed")


def _rob_older(a_flag, a_val, a_former, b_flag, b_val, b_former):
    """Independent wrap-aware ROB age comparator (a strictly older than b)."""
    if a_flag == b_flag and a_val == b_val:
        if a_former != b_former:
            return a_former > b_former
        return False
    return bool((a_flag ^ b_flag) ^ (a_val < b_val))


def _lane_rob(lane):
    return (
        int(lane.get("bits_uop_robIdx_flag", 0)),
        int(lane.get("bits_uop_robIdx_value", 0)),
        int(lane.get("bits_uop_robIdx_isFormer", 0)),
    )


def _req_rob(request):
    return (
        int(request.bits_uop_robIdx_flag),
        int(request.bits_uop_robIdx_value),
        int(request.bits_uop_robIdx_isFormer),
    )


def _lane_key(lane):
    return (
        int(lane.get("bits_uop_robIdx_flag", 0)),
        int(lane.get("bits_uop_robIdx_value", 0)),
        int(lane.get("bits_uop_robIdx_isFormer", 0)),
        int(lane.get("bits_paddr", 0)),
        int(lane.get("bits_vaddr", 0)),
        int(lane.get("bits_nc", 0)),
        int(lane.get("bits_memBackTypeMM", 0)),
    )


def _redirect_covers(redirect, rob_flag, rob_val, rob_former):
    """Independent current-pipe ROB needFlush coverage rule."""
    if not redirect or not redirect.get("valid"):
        return False
    rflag = int(redirect.get("bits_robIdx_flag", 0))
    rval = int(redirect.get("bits_robIdx_value", 0))
    rformer = int(redirect.get("bits_robIdx_isFormer", 0))
    same_ptr = rflag == rob_flag and rval == rob_val
    if same_ptr:
        if rformer == rob_former:
            return bool(redirect.get("bits_level", 0))
        return bool((not rob_former) and rformer)
    flag_diff = rflag ^ rob_flag
    return bool(flag_diff ^ (rob_val > rval))


def _pending_permits(req_rob, pending):
    """Independent ROB pendingPtr permit relation for MMIO (wrap-aware)."""
    if not pending:
        return False
    pflag = int(pending.get("flag", 0))
    pval = int(pending.get("value", 0))
    pformer = int(pending.get("isFormer", 0))
    rflag, rval, rformer = req_rob
    if rflag == pflag and rval == pval:
        if rformer == pformer:
            return True
        return bool(rformer == 1 and pformer == 0)
    return bool((rflag ^ pflag) ^ (rval < pval))


def _lane_filter_reason(lane, redirect):
    if not lane or not lane.get("valid"):
        return None
    if any(int(lane.get(field, 0)) for field in _EXCEPTION_FIELDS):
        return "exception"
    if int(lane.get("bits_rep_info_need_rep", 0)) and not int(
        lane.get("bits_rep_info_cause_0", 0)
    ):
        return "need_rep"
    nc = int(lane.get("bits_nc", 0))
    mmio = int(lane.get("bits_mmio", 0))
    if not nc and not mmio:
        return "attr"
    if nc and mmio:
        return "attr"
    flag, val, former = _lane_rob(lane)
    if _redirect_covers(redirect, flag, val, former):
        return "redirect_cover"
    return "accepted"


def _sort_admitted(lanes_with_index):
    def compare(a, b):
        a_flag, a_val, a_former = _lane_rob(a[1])
        b_flag, b_val, b_former = _lane_rob(b[1])
        if _rob_older(a_flag, a_val, a_former, b_flag, b_val, b_former):
            return -1
        if _rob_older(b_flag, b_val, b_former, a_flag, a_val, a_former):
            return 1
        return a[0] - b[0]

    return sorted(lanes_with_index, key=cmp_to_key(compare))


class _GroupAdapter:
    """Adapt keyword field observations to CoverGroup.sample(mapping)."""

    def __init__(self, group):
        self._group = group

    def sample(self, **fields):
        return self._group.sample(fields)


class TransactionCoverageSampler:
    """Derive and sample transaction-level coverage from observed beats."""

    def __init__(self, groups):
        self.groups = {
            name: _GroupAdapter(group) for name, group in groups.items()
        }
        self.active_keys = []
        self.release_seen = False
        self.seen_sids = set()
        self.reject_events = 0
        self.consecutive_rejects = 0
        self.pending_rejections = deque()
        self.redirect_history = deque(maxlen=3)
        self.consumed_counts = {}
        self.uid_consume_ticks = {}

    # -- ledger helpers ----------------------------------------------------

    @staticmethod
    def _best_lifecycle(checker, key):
        candidates = [
            lifecycle
            for lifecycle in checker.requests.values()
            if request_match_key(lifecycle.request) == key
        ]
        if not candidates:
            return None
        active = [
            lifecycle
            for lifecycle in candidates
            if lifecycle.state not in _RELEASED_STATES
        ]
        if active:
            return active[-1]
        return candidates[-1]

    def _prune_released(self, checker, tick):
        released = False
        remaining = []
        for key in self.active_keys:
            lifecycle = self._best_lifecycle(checker, key)
            if lifecycle is not None and lifecycle.state in _RELEASED_STATES:
                if lifecycle.consumed_tick is not None:
                    rel_tick = lifecycle.consumed_tick
                elif lifecycle.cancelled_tick is not None:
                    rel_tick = lifecycle.cancelled_tick
                elif lifecycle.completed_tick is not None:
                    rel_tick = lifecycle.completed_tick
                else:
                    rel_tick = None
                if rel_tick is not None and rel_tick < tick:
                    released = True
                    continue
            remaining.append(key)
        self.active_keys = remaining
        return released

    @staticmethod
    def _active_lifecycles(checker):
        return [
            lifecycle
            for lifecycle in checker.requests.values()
            if lifecycle.state in _ACTIVE_STATES
        ]

    def _classify_bypass_lane(self, plain, lane, lifecycles):
        s0 = plain.get(f"bypass_{lane}_s0req")
        if not s0 or not s0.get("valid"):
            return "valid_zero", None
        lq_flag = int(s0.get("bits_lqIdx_flag", 0))
        lq_val = int(s0.get("bits_lqIdx_value", 0))
        is_nc = bool(s0.get("bits_isNCReplay", 0))
        is_mmio = bool(s0.get("bits_isMMIOReplay", 0))
        candidates = [
            lifecycle
            for lifecycle in lifecycles
            if lifecycle.request.bits_uop_lqIdx_flag == lq_flag
            and lifecycle.request.bits_uop_lqIdx_value == lq_val
        ]
        if not candidates:
            return "nonmatch_lqidx", None

        def type_match(lifecycle):
            return (bool(lifecycle.request.bits_nc) and is_nc) or (
                bool(lifecycle.request.bits_mmio) and is_mmio
            )

        out_candidates = [
            lifecycle for lifecycle in candidates if lifecycle.state == "responded"
        ]
        matched = [lifecycle for lifecycle in out_candidates if type_match(lifecycle)]
        if matched:
            return ("nc_match" if is_nc else "mmio_match"), matched[0].uid
        if any(type_match(lifecycle) for lifecycle in candidates):
            return "nonmatch_not_out", None
        return "nonmatch_type", None

    # -- main sampling entry ----------------------------------------------

    def observe(self, snapshot, checker):
        plain = snapshot.as_dict()
        tick = snapshot.tick
        groups = self.groups
        reqs = [plain.get(f"req_{index}", {}) for index in range(3)]
        redirect = plain.get("redirect", {}) or {}
        uncache_req = plain.get("uncache_req", {}) or {}
        ready = int(plain.get("uncache_req_ready", 0))
        id_resp = plain.get("uncache_id_resp", {}) or {}
        resp = plain.get("uncache_resp", {}) or {}
        rollback = plain.get("rollback", {}) or {}
        exception_info = plain.get("exception_info", {}) or {}
        mmio_wakeup = plain.get("mmio_wakeup", {}) or {}
        nc_wakeup = plain.get("nc_wakeup", {}) or {}
        pending = plain.get("rob_pending", {}) or {}

        self.redirect_history.append((tick, dict(redirect)))

        lifecycles = list(checker.requests.values())
        active_lifecycles = self._active_lifecycles(checker)
        released_before = self._prune_released(checker, tick)
        if released_before:
            self.release_seen = True

        # ---- sort_filter --------------------------------------------------
        valid_indices = [index for index in range(3) if reqs[index].get("valid")]
        lane_mask = sum(
            (int(reqs[index].get("valid", 0)) & 1) << index for index in range(3)
        )
        lane_count = len(valid_indices)
        if lane_count == 3:
            ordered = _sort_admitted([(index, reqs[index]) for index in valid_indices])
            permutation = _PERMUTATION_INDEX[tuple(item[0] for item in ordered)]
        else:
            permutation = 6

        if lane_count < 2:
            age_boundary = 5
        else:
            robs = {index: _lane_rob(reqs[index]) for index in valid_indices}
            pairs = list(combinations(valid_indices, 2))
            if any(robs[a] == robs[b] for a, b in pairs):
                age_boundary = 3
            else:
                same_value_pairs = [
                    (a, b)
                    for a, b in pairs
                    if robs[a][:2] == robs[b][:2] and robs[a][2] != robs[b][2]
                ]
                if same_value_pairs:
                    needs_former = any(
                        (robs[a][2] == 1 and a > b) or (robs[b][2] == 1 and b > a)
                        for a, b in same_value_pairs
                    )
                    age_boundary = 1 if needs_former else 2
                elif any(
                    robs[a][0] != robs[b][0]
                    and (
                        (robs[a][1] >= 0xC0 and robs[b][1] <= 0x3F)
                        or (robs[b][1] >= 0xC0 and robs[a][1] <= 0x3F)
                    )
                    for a, b in pairs
                ):
                    age_boundary = 4
                else:
                    age_boundary = 0

        reasons = {
            reason
            for reason in (
                _lane_filter_reason(reqs[index], redirect) for index in valid_indices
            )
            if reason is not None
        }
        if not reasons:
            filter_reason = 99
        elif reasons == {"accepted"}:
            filter_reason = 0
        elif len(reasons) > 1:
            filter_reason = 5
        else:
            filter_reason = {
                "exception": 1,
                "need_rep": 2,
                "attr": 3,
                "redirect_cover": 4,
            }.get(next(iter(reasons)), 99)

        exception_bits = 0
        for index in valid_indices:
            exception_bits += sum(
                int(reqs[index].get(field, 0)) for field in _EXCEPTION_FIELDS
            )
        exception_present = 0 if exception_bits == 0 else (1 if exception_bits == 1 else 2)

        if valid_indices:
            first = reqs[valid_indices[0]]
            need_rep_cause = (
                int(first.get("bits_rep_info_need_rep", 0)) * 2
                + int(first.get("bits_rep_info_cause_0", 0))
            )
        else:
            need_rep_cause = 0

        if not valid_indices:
            attr_class = 0
        else:
            classes = set()
            for index in valid_indices:
                lane = reqs[index]
                nc = int(lane.get("bits_nc", 0))
                mmio = int(lane.get("bits_mmio", 0))
                if nc and not mmio:
                    classes.add(1)
                elif mmio and not nc:
                    classes.add(2)
                elif not nc and not mmio:
                    classes.add(0)
                else:
                    classes.add(99)
            if 99 in classes:
                attr_class = 99
            elif len(classes) == 1:
                attr_class = next(iter(classes))
            else:
                attr_class = 1 if 1 in classes else 2

        if not redirect.get("valid") or not valid_indices:
            redirect_cover = 0
        elif any(
            _redirect_covers(redirect, *_lane_rob(reqs[index]))
            for index in valid_indices
        ):
            redirect_cover = 1
        else:
            redirect_cover = 2

        groups["loadqueueuncache.sort_filter"].sample(
            lane_valid_mask=lane_mask,
            valid_lane_count=lane_count,
            lane_permutation=permutation,
            age_boundary=age_boundary,
            filter_reason=filter_reason,
            exception_vec_present=exception_present,
            need_rep_cause=need_rep_cause,
            attr_class=attr_class,
            redirect_cover=redirect_cover,
        )

        # ---- alloc_capacity ----------------------------------------------
        admitted = []
        for index in valid_indices:
            if _lane_filter_reason(reqs[index], redirect) == "accepted":
                admitted.append((index, reqs[index]))
        ordered_admitted = _sort_admitted(admitted)
        active_before = len(self.active_keys)
        free = max(0, 16 - active_before)
        accepted_now = min(len(ordered_admitted), free)
        rejected_now = len(ordered_admitted) - accepted_now
        for index, lane in ordered_admitted[:accepted_now]:
            self.active_keys.append(_lane_key(lane))

        bypass_active_lanes = [
            lane
            for lane in range(3)
            if (plain.get(f"bypass_{lane}_s0req", {}) or {}).get("valid")
        ]
        same_cycle_consume = False
        for lane in bypass_active_lanes:
            match_class, _uid = self._classify_bypass_lane(plain, lane, lifecycles)
            if match_class in ("nc_match", "mmio_match"):
                same_cycle_consume = True
                break

        if rejected_now > 0:
            self.reject_events += 1
            self.consecutive_rejects += 1
            oldest_index, oldest_lane = ordered_admitted[accepted_now]
            self.pending_rejections.append(
                {
                    "rejected_count": rejected_now,
                    "accepted_count": accepted_now,
                    "oldest": oldest_lane,
                    "oldest_key": _lane_key(oldest_lane),
                    "consecutive": min(3, self.consecutive_rejects),
                }
            )
        else:
            self.consecutive_rejects = 0

        remaining_bin = {0: 0, 1: 1, 2: 2, 3: 3}.get(free, 4)
        groups["loadqueueuncache.alloc_capacity"].sample(
            accepted_count=accepted_now,
            remaining_before=remaining_bin,
            rejected_count=rejected_now,
            alloc_free_same_cycle=1
            if (accepted_now > 0 and same_cycle_consume)
            else 0,
            reuse_after_release=1 if (accepted_now > 0 and self.release_seen) else 0,
            pool_round=min(3, self.reject_events + 1),
            fill_state=2
            if rejected_now > 0
            else (1 if active_before + accepted_now >= 16 else 0),
        )

        # ---- rollback -----------------------------------------------------
        if rollback.get("valid"):
            info = self.pending_rejections.popleft() if self.pending_rejections else None
            if info is not None:
                oldest = info["oldest"]
                expected_identity = (
                    int(oldest.get("bits_uop_ftqPtr_flag", 0)),
                    int(oldest.get("bits_uop_ftqPtr_value", 0)),
                    int(oldest.get("bits_uop_ftqOffset", 0)),
                    int(oldest.get("bits_uop_isRVC", 0)),
                    int(oldest.get("bits_uop_robIdx_flag", 0)),
                    int(oldest.get("bits_uop_robIdx_value", 0)),
                    int(oldest.get("bits_uop_robIdx_isFormer", 0)),
                )
                observed_identity = (
                    int(rollback.get("bits_ftqIdx_flag", 0)),
                    int(rollback.get("bits_ftqIdx_value", 0)),
                    int(rollback.get("bits_ftqOffset", 0)),
                    int(rollback.get("bits_isRVC", 0)),
                    int(rollback.get("bits_robIdx_flag", 0)),
                    int(rollback.get("bits_robIdx_value", 0)),
                    int(rollback.get("bits_robIdx_isFormer", 0)),
                )
                selected_rank = 0 if observed_identity == expected_identity else 99
                reject_scope = 0 if info["accepted_count"] > 0 else 1
                rejected_count = info["rejected_count"]
                consecutive = info["consecutive"]
                any_cover = False
                any_redirect = False
                for _rtick, redir in self.redirect_history:
                    if redir.get("valid"):
                        any_redirect = True
                        if _redirect_covers(redir, *_lane_rob(oldest)):
                            any_cover = True
                if any_cover:
                    rollback_redirect = 99
                elif any_redirect:
                    rollback_redirect = 2
                else:
                    rollback_redirect = 0
            else:
                selected_rank = 99
                reject_scope = 99
                rejected_count = 99
                consecutive = 99
                rollback_redirect = 99
            groups["loadqueueuncache.rollback"].sample(
                rejected_count=rejected_count,
                reject_scope=reject_scope,
                selected_rank=selected_rank,
                ftq_idx_flag=int(rollback.get("bits_ftqIdx_flag", 0)),
                is_rvc=int(rollback.get("bits_isRVC", 0)),
                level=int(rollback.get("bits_level", 0)),
                rob_idx_is_former=int(rollback.get("bits_robIdx_isFormer", 0)),
                redirect_cover=rollback_redirect,
                consecutive_reject=consecutive,
            )

        # ---- arb_pipe -----------------------------------------------------
        mmio_lifecycles = [
            lifecycle
            for lifecycle in active_lifecycles
            if lifecycle.request.bits_mmio
        ]
        if not mmio_lifecycles:
            mmio_permit = 2
        elif any(
            lifecycle.state in ("accepted", "responded", "consumed")
            for lifecycle in mmio_lifecycles
        ):
            mmio_permit = 1
        elif any(
            _pending_permits(_req_rob(lifecycle.request), pending)
            for lifecycle in mmio_lifecycles
        ):
            mmio_permit = 1
        else:
            mmio_permit = 0

        mmio_select_high = any(
            lifecycle.request.bits_mmio
            and (
                lifecycle.state in ("accepted", "responded", "consumed")
                or (
                    lifecycle.state == "offered"
                    and _pending_permits(_req_rob(lifecycle.request), pending)
                )
            )
            for lifecycle in lifecycles
        )

        if uncache_req.get("valid"):
            handshake_state = 2 if ready else 1
            request_type = 1 if uncache_req.get("bits_memBackTypeMM") else 0
            ready_value = 1 if ready else 0
        else:
            handshake_state = 0
            request_type = 99
            ready_value = 99

        if uncache_req.get("valid") and uncache_req.get("bits_nc"):
            nc_group = 0 if int(uncache_req.get("bits_id", 0)) < 8 else 1
        else:
            nc_group = 2

        nc_candidate_withdrawn = 0
        if redirect.get("valid"):
            for lifecycle in lifecycles:
                if (
                    lifecycle.state == "offered"
                    and lifecycle.request.bits_nc
                    and _redirect_covers(redirect, *_req_rob(lifecycle.request))
                ):
                    nc_candidate_withdrawn = 1
                    break

        groups["loadqueueuncache.arb_pipe"].sample(
            handshake_state=handshake_state,
            request_type=request_type,
            mmio_permit=mmio_permit,
            mmio_select_active=1 if mmio_select_high else 0,
            nc_group=nc_group,
            ready_value=ready_value,
            redirect_while_captured=1
            if (redirect.get("valid") and uncache_req.get("valid"))
            else 0,
            priority_change_with_nc_buffered=1
            if (
                mmio_select_high
                and uncache_req.get("valid")
                and uncache_req.get("bits_nc")
            )
            else 0,
            nc_candidate_withdrawn=nc_candidate_withdrawn,
        )

        # ---- resp_route ---------------------------------------------------
        if id_resp.get("valid"):
            mid_value = int(id_resp.get("bits_mid", 0))
            sid_reuse = 99
            if mid_value <= 15:
                sid = int(id_resp.get("bits_sid", 0))
                sid_reuse = 1 if sid in self.seen_sids else 0
                self.seen_sids.add(sid)
        else:
            mid_value = 99
            sid_reuse = 99

        if resp.get("valid"):
            sid = int(resp.get("bits_id", 0))
            matched = [
                binding
                for binding in checker.agent.bindings_for_sid(sid)
                if binding.responded_tick == tick
            ]
            if matched:
                resp_match = 0
                sid_merge = 0 if len(matched) == 1 else 1
                error_nderr = (
                    int(resp.get("bits_error", 0)) * 2 + int(resp.get("bits_nderr", 0))
                )
                pending_before = [
                    lifecycle
                    for lifecycle in checker.requests.values()
                    if lifecycle.accepted_tick is not None
                    and (
                        lifecycle.responded_tick is None
                        or lifecycle.responded_tick == tick
                    )
                ]
                if pending_before:
                    oldest_pending = min(
                        pending_before, key=lambda lifecycle: lifecycle.accepted_tick
                    )
                    matched_mids = {binding.mid for binding in matched}
                    resp_order = (
                        0 if oldest_pending.mid in matched_mids else 1
                    )
                else:
                    resp_order = 0
            else:
                awaiting_bind = any(
                    lifecycle.state == "accepted" and lifecycle.bound_tick is None
                    for lifecycle in checker.requests.values()
                )
                resp_match = 2 if awaiting_bind else 1
                sid_merge = 99
                error_nderr = (
                    int(resp.get("bits_error", 0)) * 2 + int(resp.get("bits_nderr", 0))
                )
                resp_order = 99
        else:
            resp_match = 99
            sid_merge = 99
            error_nderr = 99
            resp_order = 99

        groups["loadqueueuncache.resp_route"].sample(
            mid_value=mid_value,
            idresp_event=1 if id_resp.get("valid") else 0,
            resp_event=1 if resp.get("valid") else 0,
            resp_match=resp_match,
            sid_merge=sid_merge,
            resp_order=resp_order,
            error_nderr=error_nderr,
            sid_reuse=sid_reuse,
        )

        # ---- wake_bypass --------------------------------------------------
        if mmio_wakeup.get("valid") and nc_wakeup.get("valid"):
            wakeup_type = 2
            waiting = [
                lifecycle
                for lifecycle in lifecycles
                if lifecycle.state == "responded"
                and (lifecycle.request.bits_mmio or lifecycle.request.bits_nc)
            ]
        elif mmio_wakeup.get("valid"):
            wakeup_type = 0
            waiting = [
                lifecycle
                for lifecycle in lifecycles
                if lifecycle.state == "responded" and lifecycle.request.bits_mmio
            ]
        elif nc_wakeup.get("valid"):
            wakeup_type = 1
            waiting = [
                lifecycle
                for lifecycle in lifecycles
                if lifecycle.state == "responded" and lifecycle.request.bits_nc
            ]
        else:
            wakeup_type = 99
            waiting = []
        wakeup_multi = (1 if len(waiting) > 1 else 0) if wakeup_type != 99 else 99

        error_domain = 99
        s2_data_class = 99
        for lane in range(3):
            s2 = plain.get(f"bypass_{lane}_s2resp", {}) or {}
            if s2.get("valid"):
                error_domain = int(s2.get("bits_derr", 0)) * 2 + int(
                    s2.get("bits_nderr", 0)
                )
                s2_data_class = 0 if int(s2.get("bits_data", 0)) == 0 else 1
                break

        lane_classes = {}
        lane_targets = {}
        for lane in bypass_active_lanes:
            match_class, target = self._classify_bypass_lane(plain, lane, lifecycles)
            lane_classes[lane] = match_class
            lane_targets[lane] = target
        target_counts = {}
        for lane in bypass_active_lanes:
            target = lane_targets.get(lane)
            if target is not None:
                target_counts[target] = target_counts.get(target, 0) + 1
        matched_targets = set(target_counts)
        if matched_targets:
            # Multiple lanes matching distinct entries on one s0Req beat consume
            # those entries on the same edge; record the distinct target count
            # against that beat so a later exceptionInfo beat can classify the
            # same-beat multi-entry priority case.
            self.consumed_counts[tick] = len(matched_targets)
            for target in matched_targets:
                self.uid_consume_ticks.setdefault(target, tick)
            self.uid_consume_ticks = {
                uid: ctick
                for uid, ctick in self.uid_consume_ticks.items()
                if ctick >= tick - 64
            }
            self.consumed_counts = {
                ctick: count
                for ctick, count in self.consumed_counts.items()
                if ctick >= tick - 32
            }
        if not target_counts:
            repeat_lane = 99
        else:
            max_count = max(target_counts.values())
            repeat_lane = min(2, max_count - 1)

        if not bypass_active_lanes:
            bypass_lane_value = 99
        elif len(bypass_active_lanes) == 1:
            bypass_lane_value = bypass_active_lanes[0]
        else:
            bypass_lane_value = 3

        match_code = {
            "nc_match": 0,
            "mmio_match": 1,
            "nonmatch_type": 2,
            "nonmatch_lqidx": 3,
            "nonmatch_not_out": 4,
            "valid_zero": 5,
        }
        if not bypass_active_lanes:
            groups["loadqueueuncache.wake_bypass"].sample(
                wakeup_type=wakeup_type,
                wakeup_multi=wakeup_multi,
                bypass_lane=bypass_lane_value,
                bypass_match=5,
                repeat_lane=repeat_lane,
                error_domain=error_domain,
                s2_data_class=s2_data_class,
            )
        else:
            for lane in bypass_active_lanes:
                groups["loadqueueuncache.wake_bypass"].sample(
                    wakeup_type=wakeup_type,
                    wakeup_multi=wakeup_multi,
                    bypass_lane=bypass_lane_value,
                    bypass_match=match_code[lane_classes[lane]],
                    repeat_lane=repeat_lane,
                    error_domain=error_domain,
                    s2_data_class=s2_data_class,
                )

        # ---- exception_info ----------------------------------------------
        if exception_info.get("valid"):
            exc_event = None
            for event in reversed(checker.events):
                if event.get("kind") == "exception_info" and event.get("tick") == tick:
                    exc_event = event
                    break
            lifecycle = None
            if exc_event is not None and exc_event.get("uid") is not None:
                lifecycle = checker.requests.get(exc_event["uid"])
            if lifecycle is None:
                observed_rob = (
                    int(exception_info.get("bits_robIdx_flag", 0)),
                    int(exception_info.get("bits_robIdx_value", 0)),
                    int(exception_info.get("bits_robIdx_isFormer", 0)),
                )
                for candidate in checker.requests.values():
                    if _req_rob(candidate.request) == observed_rob and candidate.state in (
                        "consumed",
                        "completed",
                    ):
                        lifecycle = candidate
                        break
            set_indices = [
                index
                for index, field in enumerate(_EXCEPTION_OUT_FIELDS)
                if int(exception_info.get(field, 0))
            ]
            if not set_indices:
                vec_class = 0
                bit_index = 10
            elif len(set_indices) == 1:
                vec_class = 1
                bit_index = set_indices[0]
            else:
                vec_class = 2
                bit_index = set_indices[0]
            if bit_index not in (2, 7, 10):
                bit_index = 99
            if lifecycle is not None and int(exception_info.get("bits_vaddr", 0)) == int(
                lifecycle.request.bits_fullva
            ):
                vaddr_source = 0
            else:
                vaddr_source = 99
            consumed_now = 0
            if lifecycle is not None:
                consume_tick = self.uid_consume_ticks.get(lifecycle.uid)
                if consume_tick is not None:
                    consumed_now = self.consumed_counts.get(consume_tick, 0)
            groups["loadqueueuncache.exception_info"].sample(
                exception_vec_class=vec_class,
                exception_bit_index=bit_index,
                vaddr_source=vaddr_source,
                gpaddr_high_nonzero=1
                if ((int(exception_info.get("bits_gpaddr", 0)) >> 50) & 0x3FFF)
                else 0,
                is_hyper=int(exception_info.get("bits_isHyper", 0)),
                vsnonleaf=int(exception_info.get("bits_isForVSnonLeafPTE", 0)),
                multi_entry_priority=1 if consumed_now >= 2 else 0,
                rob_idx_is_former=int(exception_info.get("bits_robIdx_isFormer", 0)),
            )

        # ---- reset_flush --------------------------------------------------
        if not redirect.get("valid"):
            redirect_current = 0
        elif any(
            _redirect_covers(redirect, *_req_rob(lifecycle.request))
            for lifecycle in active_lifecycles
        ):
            redirect_current = 1
        else:
            redirect_current = 2
        redirect_with_candidate = (
            1
            if redirect.get("valid")
            and any(
                lifecycle.state == "offered" and lifecycle.request.bits_nc
                for lifecycle in lifecycles
            )
            else 0
        )
        groups["loadqueueuncache.reset_flush"].sample(
            reset_seen=1 if int(plain.get("reset", 0)) else 0,
            redirect_current=redirect_current,
            redirect_with_buffered_req=1
            if (redirect.get("valid") and uncache_req.get("valid"))
            else 0,
            redirect_with_candidate=redirect_with_candidate,
            redirect_level=int(redirect.get("bits_level", 0)),
        )

        # ---- idle_observability ------------------------------------------
        if any(lifecycle.request.bits_mmio for lifecycle in active_lifecycles):
            activity_class = 2
        elif any(lifecycle.request.bits_nc for lifecycle in active_lifecycles):
            activity_class = 1
        else:
            activity_class = 0
        nonmatch_bypass = 0
        for lane in bypass_active_lanes:
            if lane_classes.get(lane) in (
                "nonmatch_type",
                "nonmatch_lqidx",
                "nonmatch_not_out",
            ):
                nonmatch_bypass = 1
                break
        inputs_active = bool(
            any(reqs[index].get("valid") for index in range(3))
            or redirect.get("valid")
            or id_resp.get("valid")
            or resp.get("valid")
            or bypass_active_lanes
        )
        if inputs_active:
            side_effect_output_valid = 99
        else:
            out_valid = bool(
                uncache_req.get("valid")
                or mmio_wakeup.get("valid")
                or nc_wakeup.get("valid")
                or rollback.get("valid")
                or exception_info.get("valid")
            )
            if not out_valid:
                for lane in range(3):
                    if (
                        (plain.get(f"bypass_{lane}_s1resp", {}) or {}).get("valid")
                        or (plain.get(f"bypass_{lane}_s2resp", {}) or {}).get("valid")
                    ):
                        out_valid = True
                        break
            side_effect_output_valid = 1 if out_valid else 0
        groups["loadqueueuncache.idle_observability"].sample(
            mmio_busy=int(plain.get("mmio_busy", 0)),
            activity_class=activity_class,
            all_req_valid_zero=1
            if all(not reqs[index].get("valid") for index in range(3))
            else 0,
            nonmatch_bypass=nonmatch_bypass,
            side_effect_output_valid=side_effect_output_valid,
        )

        # ---- observability ------------------------------------------------
        if uncache_req.get("valid") and ready and int(uncache_req.get("bits_data", 0)) == 0:
            req_data_class = 0
        else:
            req_data_class = 99
        if exception_info.get("valid"):
            gpaddr_high14 = (
                1
                if ((int(exception_info.get("bits_gpaddr", 0)) >> 50) & 0x3FFF)
                else 0
            )
        else:
            gpaddr_high14 = 99
        groups["loadqueueuncache.observability"].sample(
            req_data_class=req_data_class,
            gpaddr_high14=gpaddr_high14,
            uncache_req_ready=ready,
            req_valid_with_ready_low=1
            if (uncache_req.get("valid") and not ready)
            else 0,
        )
