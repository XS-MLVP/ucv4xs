"""Independent coverage classification observer for VirtualLoadQueue.

Consumes the same immutable rising-edge snapshots as the checker and derives
functional-coverage classification context from the contract ledger (input
history and observed outputs), never from DUT internals.  Out-of-domain
self-test traffic disables tracking until the next reset instead of raising.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

LQ_SLOT_COUNT = 120
COMMIT_WIDTH = 8


def ptr_of(serial: int) -> Tuple[int, int]:
    serial = int(serial)
    return (serial // LQ_SLOT_COUNT) % 2, serial % LQ_SLOT_COUNT


def _need_flush(slot_flag, slot_value, slot_former, redirect) -> bool:
    valid, level, red_flag, red_value, red_former = redirect
    if not valid:
        return False
    same = slot_flag == red_flag and slot_value == red_value
    same_former = same and slot_former == red_former
    circular_younger = bool(slot_flag ^ red_flag ^ int(slot_value > red_value))
    former_targets_latter = same and (not slot_former) and bool(red_former)
    return (bool(level) and same_former) or circular_younger or former_targets_latter


@dataclass
class Slot:
    uid: int
    serial: int
    rob_flag: int
    rob_value: int
    rob_former: int
    completed: bool = False


@dataclass
class Transition:
    expected: Dict[str, int]
    published_uids: Tuple[int, ...]
    published_serials: Tuple[int, ...]
    commit_serials: Tuple[int, ...]
    cancel_uids: Tuple[int, ...]
    completed_uids: Tuple[int, ...]
    suppressed_uids: Tuple[int, ...]
    legal_completed_uids: Tuple[int, ...]
    suppressed_head_uid: Optional[int]
    legal_head_uid: Optional[int]
    pattern: str
    capacity_event: str
    cancel_scope: str
    rob_wrap: bool
    same_dispatch_cancelled: bool
    redirect_excluded_completed: bool
    recovered_interval: bool
    pending_cancel_revive: Tuple[int, ...]
    non_head_completion_while_head_incomplete: bool
    backward_wrap: bool
    tail_class: str
    reuse_uids: Tuple[int, ...]
    reuse_serial_by_uid: Dict[int, int]
    new_alloc_uids: Tuple[int, ...]
    live_before: int
    new_abs_deq: int
    new_abs_enq: int
    pre_abs_enq: int


class CoverageObserver:
    """Contract-ledger observer producing coverage classification fields."""

    def __init__(self) -> None:
        self._reset_ledger()
        self._last_transition: Optional[Transition] = None
        self._pending_expected = self._baseline()
        self._in_reset = False
        self._reset_context_latch = ""
        self._post_reset = False
        self._reset_old_state = False
        self._post_reset_baseline_done = False
        self._reset_leak_done = False
        self._post_reset_new_closure_done = False
        self._post_reset_uids: Set[int] = set()
        self._post_reset_completed_uids: Set[int] = set()
        self._tracking = True
        self._prev_stall = 0
        self._prev_deq_valid = 0
        self._prev_ptr_value = None
        self._wrap_count = 0
        self._multi_lap_done = False
        self._reuse_pending: Set[int] = set()
        self._completion_counts: Dict[int, int] = {}
        self._suppressed_counts: Dict[int, int] = {}
        self._head_block_uid: Optional[int] = None
        self._head_block_edges = 0
        self._head_block_done = False
        self._last_report_tick = None
        self._redirect_cluster = 0
        self._last_redirect_tick = None
        self._recovery_age = 0
        self._recovery_active = False
        self._idle_stable_edges = 0
        self._capacity_event_seen = False
        self._redirect_seen_in_scenario = False
        self._canceled_uids: Set[int] = set()
        self._survivor_uids: Set[int] = set()
        self._pending_cancel_revive_uids: Set[int] = set()
        self._pending_zero_latency_uids: Set[int] = set()
        self._pending_backward_wrap = False
        self._seq = 0

    def _baseline(self) -> Dict[str, int]:
        return {
            "ld_wb_ptr_flag": 0,
            "ld_wb_ptr_value": 0,
            "lq_deq_valid": 0,
            "lq_deq_bits": 0,
            "lq_redirect_valid": 0,
            "lq_redirect_flag": 0,
            "lq_redirect_value": 0,
            "lq_recover_stall": 0,
        }

    def _reset_ledger(self) -> None:
        self.abs_enq = 0
        self.abs_deq = 0
        self.slots: Dict[int, Slot] = {}
        self.prepared = 0
        self._prepared_slots: List[Tuple[int, int]] = []
        self.last_cycle_redirect = False
        self.last_last_cycle_redirect = False
        self.redirect_cancel_count = 0
        self.last_need_cancel_count = 0
        self.last_enq_cancel = 0
        self._next_uid = 0
        self.allocated_streams = 0
        self.released_streams = 0
        self.cancelled_streams = 0
        self.cancelled_dispatch_streams = 0
        self._phys_last_serial: Dict[int, int] = {}
        self._phys_used: Set[int] = set()
        self._interval_records: List[Dict[str, Any]] = []
        self._canceled_uids = set()
        self._survivor_uids = set()
        self._pending_cancel_revive_uids = set()
        self._pending_zero_latency_uids = set()
        self._completion_counts = {}
        self._suppressed_counts = {}
        self._head_block_uid = None
        self._head_block_edges = 0
        self._head_block_done = False
        self._reuse_serial_by_uid: Dict[int, int] = {}
        self._reuse_pending = set()
        self._capacity_event_seen = False
        self._redirect_seen_in_scenario = False
        self._pending_backward_wrap = False
        self._prev_ptr_value = None
        self._wrap_count = 0
        self._multi_lap_done = False
        self._activity_seen = False

    @staticmethod
    def _raw_out(snapshot: Any) -> Dict[str, int]:
        out = tuple(int(v) for v in snapshot.out)
        return {
            "ld_wb_ptr_flag": out[0],
            "ld_wb_ptr_value": out[1],
            "lq_deq_valid": out[2],
            "lq_deq_bits": out[3],
            "lq_redirect_valid": out[4],
            "lq_redirect_flag": out[5],
            "lq_redirect_value": out[6],
            "lq_recover_stall": out[7],
        }

    @staticmethod
    def _compare(expected: Dict[str, int], actual: Dict[str, int]) -> bool:
        if expected["ld_wb_ptr_flag"] != actual["ld_wb_ptr_flag"]:
            return False
        if expected["ld_wb_ptr_value"] != actual["ld_wb_ptr_value"]:
            return False
        if expected["lq_deq_valid"] != actual["lq_deq_valid"]:
            return False
        if expected["lq_deq_valid"] and expected["lq_deq_bits"] != actual["lq_deq_bits"]:
            return False
        if expected["lq_redirect_valid"] != actual["lq_redirect_valid"]:
            return False
        if expected["lq_redirect_valid"]:
            if expected["lq_redirect_flag"] != actual["lq_redirect_flag"]:
                return False
            if expected["lq_redirect_value"] != actual["lq_redirect_value"]:
                return False
        if expected["lq_recover_stall"] != actual["lq_recover_stall"]:
            return False
        return True

    @staticmethod
    def _is_baseline(actual: Dict[str, int]) -> bool:
        return (
            actual["ld_wb_ptr_flag"] == 0
            and actual["ld_wb_ptr_value"] == 0
            and actual["lq_deq_valid"] == 0
            and actual["lq_redirect_valid"] == 0
            and actual["lq_recover_stall"] == 0
        )

    def _invariant_balanced(self) -> bool:
        return self.allocated_streams == (
            self.released_streams
            + self.cancelled_streams
            + len(self.slots)
            + self.prepared
        )

    def _classify_reset_context(self, raw: Dict[str, int]) -> str:
        stale_pipeline = (
            raw["lq_deq_valid"] == 1
            or raw["lq_redirect_valid"] == 1
            or raw["ld_wb_ptr_flag"] != 0
            or raw["ld_wb_ptr_value"] != 0
        )
        if stale_pipeline:
            return "nosyncpipe"
        if (
            self.last_cycle_redirect
            or self.last_last_cycle_redirect
            or raw["lq_recover_stall"] == 1
        ):
            return "recovering"
        if self.prepared > 0 or self._prepared_slots:
            return "prepared_release"
        if self.slots:
            return "inflight"
        return "empty"

    def _consume(self, snapshot: Any) -> Transition:
        redirect = tuple(int(v) for v in snapshot.redirect)
        enq = [tuple(int(v) for v in lane) for lane in snapshot.enq]
        ldin = [tuple(int(v) for v in lane) for lane in snapshot.ldin]

        pre_abs_enq = self.abs_enq
        pre_abs_deq = self.abs_deq
        pre_prepared = self.prepared
        pre_last_cycle = self.last_cycle_redirect
        pre_last_last = self.last_last_cycle_redirect
        pre_cancel_count = self.redirect_cancel_count
        pre_slots = dict(self.slots)
        live_before = len(self.slots)

        if pre_last_cycle:
            for lane in enq:
                if lane[0]:
                    raise ValueError("dispatch on cycle after redirect")

        cancelled_serials: List[int] = []
        for slot in pre_slots.values():
            if _need_flush(slot.rob_flag, slot.rob_value, slot.rob_former, redirect):
                cancelled_serials.append(slot.serial)
        cancelled_set = set(cancelled_serials)

        valid_lanes = [lane for lane in enq if lane[0]]
        enq_advance = sum(lane[6] for lane in valid_lanes)
        enq_cancel_flow = 0
        cancel_lane_streams = 0
        same_dispatch_cancelled = False
        if redirect[0]:
            for lane in valid_lanes:
                if _need_flush(lane[1], lane[2], lane[3], redirect):
                    enq_cancel_flow += lane[6]
                    cancel_lane_streams += 1
                    same_dispatch_cancelled = True

        # full contiguous completed prefix without commit width cap
        full_prefix = 0
        for index in range(LQ_SLOT_COUNT):
            serial = pre_abs_deq + index
            if ptr_of(serial) == ptr_of(pre_abs_enq):
                break
            slot = pre_slots.get(serial % LQ_SLOT_COUNT)
            if slot is None or slot.serial != serial:
                break
            if serial in cancelled_set:
                break
            if not slot.completed:
                break
            full_prefix += 1
        commit_serials = [
            pre_abs_deq + index for index in range(min(full_prefix, COMMIT_WIDTH))
        ]
        commit_uids = [
            pre_slots[s % LQ_SLOT_COUNT].uid for s in commit_serials
        ]

        new_abs_deq = pre_abs_deq + pre_prepared
        raw_rewound = None
        tail_class = ""
        backward_wrap = False
        if pre_last_last:
            raw_rewound = pre_abs_enq - pre_cancel_count
            new_abs_enq = max(raw_rewound, new_abs_deq)
            if raw_rewound <= new_abs_deq:
                tail_class = "clamped_to_new_head"
            else:
                tail_class = "normal"
            if new_abs_enq != pre_abs_enq:
                prev_val = pre_abs_enq % LQ_SLOT_COUNT
                new_val = new_abs_enq % LQ_SLOT_COUNT
                if new_val > prev_val and new_val != prev_val:
                    backward_wrap = True
        else:
            new_abs_enq = pre_abs_enq + enq_advance

        deq_flag, deq_value = ptr_of(new_abs_deq)
        deq_valid = 1 if pre_prepared > 0 else 0
        deq_bits = pre_prepared if deq_valid else 0
        redirect_valid = 1 if pre_last_last else 0
        if redirect_valid:
            rflag, rvalue = ptr_of(new_abs_enq)
        else:
            rflag, rvalue = 0, 0
        stall = 1 if (redirect[0] or pre_last_cycle or pre_last_last) else 0
        expected = {
            "ld_wb_ptr_flag": deq_flag,
            "ld_wb_ptr_value": deq_value,
            "lq_deq_valid": deq_valid,
            "lq_deq_bits": deq_bits,
            "lq_redirect_valid": redirect_valid,
            "lq_redirect_flag": rflag,
            "lq_redirect_value": rvalue,
            "lq_recover_stall": stall,
        }

        published_slots = list(self._prepared_slots)
        if len(published_slots) != pre_prepared:
            raise ValueError("prepared batch mismatch")
        published_uids = tuple(uid for uid, _ in published_slots)
        published_serials = tuple(serial for _, serial in published_slots)
        self.released_streams += len(published_uids)

        next_prepared_slots: List[Tuple[int, int]] = []
        for serial in commit_serials:
            slot = pre_slots[serial % LQ_SLOT_COUNT]
            next_prepared_slots.append((slot.uid, serial))
            self.slots.pop(serial % LQ_SLOT_COUNT, None)

        cancel_uids: List[int] = []
        for serial in cancelled_serials:
            slot = pre_slots[serial % LQ_SLOT_COUNT]
            cancel_uids.append(slot.uid)
            self.slots.pop(serial % LQ_SLOT_COUNT, None)
            self.cancelled_streams += 1
        cancel_uid_set = set(cancel_uids)

        # interval closure via cancellation
        recovered_interval = False
        for rec in self._interval_records:
            if rec["pending"]:
                rec["pending"] -= cancel_uid_set
                if not rec["pending"] and not rec.get("closed"):
                    rec["closed"] = "recovered"
                    recovered_interval = True

        # head incomplete check before WB
        head_slot = pre_slots.get(pre_abs_deq % LQ_SLOT_COUNT)
        head_is_live = head_slot is not None and head_slot.serial == pre_abs_deq
        head_incomplete = (not head_is_live) or (not head_slot.completed)

        completed_uids: List[int] = []
        legal_completed_uids: List[int] = []
        suppressed_uids: List[int] = []
        suppressed_head_uid: Optional[int] = None
        legal_head_uid: Optional[int] = None
        pending_cancel_revive: List[int] = []
        non_head_completion = False
        for entry in ldin:
            if not entry[0]:
                continue
            value = entry[1]
            if value >= LQ_SLOT_COUNT:
                raise ValueError("writeback index out of range")
            slot = pre_slots.get(value)
            if slot is None:
                raise ValueError("writeback to unallocated slot")
            if slot.completed:
                raise ValueError("writeback to completed slot")
            if not entry[3] and entry[2]:
                completed_uids.append(slot.uid)
                if slot.uid not in cancel_uid_set:
                    legal_completed_uids.append(slot.uid)
                    live = self.slots.get(value)
                    if live is not None and live.uid == slot.uid:
                        live.completed = True
                if slot.serial == pre_abs_deq:
                    legal_head_uid = slot.uid
                elif head_incomplete:
                    non_head_completion = True
                if slot.uid in cancel_uid_set:
                    pending_cancel_revive.append(slot.uid)
            else:
                suppressed_uids.append(slot.uid)
                if slot.serial == pre_abs_deq:
                    suppressed_head_uid = slot.uid
                if slot.uid in cancel_uid_set:
                    pending_cancel_revive.append(slot.uid)

        allocated_uids: List[int] = []
        new_alloc_uids: List[int] = []
        reuse_uids: List[int] = []
        reuse_serial_by_uid: Dict[int, int] = {}
        cursor = pre_abs_enq
        for lane in enq:
            if not lane[0]:
                continue
            valid, rob_flag, rob_value, is_former, lq_flag, lq_value, num = lane
            expected_flag, expected_value = ptr_of(cursor)
            if (lq_flag, lq_value) != (expected_flag, expected_value):
                raise ValueError("dispatch lqIdx mismatch")
            cancelled_lane = redirect[0] and _need_flush(
                rob_flag, rob_value, is_former, redirect
            )
            if not cancelled_lane:
                for offset in range(num):
                    serial = cursor + offset
                    phys = serial % LQ_SLOT_COUNT
                    if phys in self.slots:
                        raise ValueError("dispatch overlaps live slot")
                    slot = Slot(
                        uid=self._next_uid,
                        serial=serial,
                        rob_flag=rob_flag,
                        rob_value=rob_value,
                        rob_former=is_former,
                        completed=False,
                    )
                    if phys in self._phys_used:
                        reuse_uids.append(slot.uid)
                        reuse_serial_by_uid[slot.uid] = serial
                    self._phys_used.add(phys)
                    self._phys_last_serial[phys] = serial
                    self._next_uid += 1
                    self.slots[phys] = slot
                    allocated_uids.append(slot.uid)
                    new_alloc_uids.append(slot.uid)
                    self.allocated_streams += 1
            cursor += num

        if new_alloc_uids:
            self._interval_records.append(
                {"pending": set(new_alloc_uids), "closed": None}
            )

        # pattern classification
        redirect_excluded_completed = False
        if redirect[0]:
            for serial in cancelled_serials:
                slot = pre_slots.get(serial % LQ_SLOT_COUNT)
                if slot is not None and slot.serial == serial and slot.completed:
                    redirect_excluded_completed = True
                    break
        pattern = ""
        if redirect_excluded_completed:
            pattern = "redirect_excluded"
        elif full_prefix > COMMIT_WIDTH:
            pattern = "max8_split"
        elif full_prefix > 0:
            for slot in pre_slots.values():
                if (
                    slot.completed
                    and slot.serial >= pre_abs_deq + full_prefix
                    and slot.serial < pre_abs_enq
                    and slot.serial not in cancelled_set
                ):
                    pattern = "partial_prefix"
                    break
        if not pattern and non_head_completion:
            pattern = "ooo_young_blocked"

        cancel_scope = ""
        if redirect[0]:
            if not cancelled_serials:
                cancel_scope = "zero"
            elif len(cancelled_serials) >= live_before:
                cancel_scope = "all"
            else:
                cancel_scope = "partial"
        rob_wrap = False
        if redirect[0]:
            for slot in pre_slots.values():
                if slot.rob_flag != redirect[2]:
                    rob_wrap = True
                    break

        # capacity boundary classification
        total_dispatch = sum(lane[6] for lane in valid_lanes)
        cross_tail = any(
            (lane[5] + lane[6]) > LQ_SLOT_COUNT for lane in valid_lanes
        )
        capacity_event = ""
        if redirect[0] and live_before >= 118:
            capacity_event = "redirect_near_full"
        elif cross_tail:
            capacity_event = "cross_tail"
        elif live_before == 119 and total_dispatch == 1:
            capacity_event = "remain1"
        elif live_before == 118 and total_dispatch == 2:
            capacity_event = "remain2"
        elif total_dispatch > 0 and live_before + total_dispatch == 120:
            capacity_event = "exact120"

        if pre_last_cycle:
            self.redirect_cancel_count = (
                self.last_need_cancel_count + self.last_enq_cancel
            )
        self.last_need_cancel_count = len(cancelled_serials)
        self.last_enq_cancel = enq_cancel_flow
        self.cancelled_dispatch_streams += enq_cancel_flow
        self.last_last_cycle_redirect = pre_last_cycle
        self.last_cycle_redirect = bool(redirect[0])
        self.abs_deq = new_abs_deq
        self.abs_enq = new_abs_enq
        self.prepared = len(commit_serials)
        self._prepared_slots = next_prepared_slots

        return Transition(
            expected=expected,
            published_uids=published_uids,
            published_serials=published_serials,
            commit_serials=tuple(commit_serials),
            cancel_uids=tuple(cancel_uids),
            completed_uids=tuple(completed_uids),
            suppressed_uids=tuple(suppressed_uids),
            legal_completed_uids=tuple(legal_completed_uids),
            suppressed_head_uid=suppressed_head_uid,
            legal_head_uid=legal_head_uid,
            pattern=pattern,
            capacity_event=capacity_event,
            cancel_scope=cancel_scope,
            rob_wrap=rob_wrap,
            same_dispatch_cancelled=same_dispatch_cancelled,
            redirect_excluded_completed=redirect_excluded_completed,
            recovered_interval=recovered_interval,
            pending_cancel_revive=tuple(pending_cancel_revive),
            non_head_completion_while_head_incomplete=non_head_completion,
            backward_wrap=backward_wrap,
            tail_class=tail_class,
            reuse_uids=tuple(reuse_uids),
            reuse_serial_by_uid=reuse_serial_by_uid,
            new_alloc_uids=tuple(new_alloc_uids),
            live_before=live_before,
            new_abs_deq=new_abs_deq,
            new_abs_enq=new_abs_enq,
            pre_abs_enq=pre_abs_enq,
        )

    def observe(self, snapshot: Any) -> Dict[str, Any]:
        self._seq += 1
        raw = self._raw_out(snapshot)
        reset = int(snapshot.reset)
        cls: Dict[str, Any] = {}

        if reset:
            if not self._in_reset:
                self._reset_context_latch = self._classify_reset_context(raw)
                self._reset_old_state = bool(
                    self.slots
                    or self.prepared
                    or self._prepared_slots
                    or self.last_cycle_redirect
                    or self.last_last_cycle_redirect
                    or not self._is_baseline(raw)
                )
                self._in_reset = True
                self._reset_ledger()
                self._last_transition = None
                self._pending_expected = self._baseline()
                self._post_reset = True
                self._post_reset_baseline_done = False
                self._reset_leak_done = False
                self._post_reset_new_closure_done = False
                self._post_reset_uids = set()
                self._post_reset_completed_uids = set()
                self._prev_stall = 0
                self._prev_deq_valid = 0
                self._recovery_active = False
                self._recovery_age = 0
                self._tracking = True
                self._pending_backward_wrap = False
            cls["reset_context"] = self._reset_context_latch
            return cls

        if self._in_reset:
            self._in_reset = False

        matches = self._compare(self._pending_expected, raw)
        last = self._last_transition

        transition: Optional[Transition] = None
        if self._tracking:
            try:
                transition = self._consume(snapshot)
            except Exception:
                self._tracking = False
                transition = None

        if self._post_reset and matches and not self.slots and self.prepared == 0:
            if not self._post_reset_baseline_done and self._is_baseline(raw):
                cls["post_reset_baseline"] = True
                self._post_reset_baseline_done = True
            if self._reset_old_state and not self._reset_leak_done and self._is_baseline(raw):
                cls["reset_leak_free"] = True
                self._reset_leak_done = True

        all_idle_inputs = not (
            int(snapshot.enq_valid_mask)
            or int(snapshot.ldin_valid_mask)
            or int(snapshot.redirect[0])
        )
        released_now = last.published_uids if last is not None else ()
        deq_valid = raw["lq_deq_valid"] == 1

        if deq_valid and matches and last is not None:
            cls["release_conservation"] = True
            for uid in released_now:
                if self._completion_counts.get(uid, 0) == 1:
                    cls["completion_once"] = True
                if uid in self._post_reset_uids and uid in self._post_reset_completed_uids:
                    if not self._post_reset_new_closure_done:
                        cls["post_reset_new_closure"] = True
                        self._post_reset_new_closure_done = True
                if uid in self._survivor_uids:
                    cls["survivor_released"] = True
                if uid in self._reuse_serial_by_uid:
                    cls["reuse_stage"] = "after_new_wb_released"
                if self._reuse_serial_by_uid.get(uid) is not None:
                    if self._redirect_seen_in_scenario:
                        cls["race_event"] = "reuse_after_recover"
            if self._canceled_uids and not (set(released_now) & self._canceled_uids):
                cls["cancelled_not_released"] = True
            if self._pending_cancel_revive_uids and not (
                set(released_now) & self._pending_cancel_revive_uids
            ):
                cls["race_cancelled_not_revived"] = True
            for rec in self._interval_records:
                if rec["pending"]:
                    rec["pending"] -= set(released_now)
                    if not rec["pending"] and not rec.get("closed"):
                        rec["closed"] = "released"
                        cls["interval_closure"] = "released"
            if raw["lq_recover_stall"] == 1 or self._prev_stall == 1 or raw["lq_redirect_valid"] == 1:
                cls["old_release_during_recover"] = True
            if all_idle_inputs:
                cls["idle_pipeline_advanced"] = True
            if self._recovery_active or raw["lq_recover_stall"] == 1 or self._prev_stall == 1:
                if not cls.get("race_event"):
                    cls["race_event"] = "release_recover"
            if self._capacity_event_seen and self._invariant_balanced():
                cls["capacity_no_loss"] = True
                cls["capacity_ledger_balanced"] = True

        if deq_valid:
            if "timing_phase_event" not in cls:
                cls["timing_phase_event"] = "n1_advance_report"
            tick = self._seq
            if self._last_report_tick is not None and tick - self._last_report_tick <= 4:
                cls["continuous_batch_mode"] = "continuous_batches"
            else:
                cls["continuous_batch_mode"] = "single_batch"
            self._last_report_tick = tick
        elif transition is not None and transition.commit_serials and not deq_valid:
            if "timing_phase_event" not in cls:
                cls["timing_phase_event"] = "n_select"

        if all_idle_inputs and not deq_valid and self._prev_deq_valid == 1 and matches:
            cls["no_repeat_scan_observed"] = True
            if "timing_phase_event" not in cls:
                cls["timing_phase_event"] = "idle_no_repeat"

        ptr_value = (raw["ld_wb_ptr_flag"], raw["ld_wb_ptr_value"])
        if self._prev_ptr_value is not None:
            if (
                self._prev_ptr_value[0] != ptr_value[0]
                and ptr_value[1] < self._prev_ptr_value[1]
            ):
                self._wrap_count += 1
            if self._wrap_count >= 2 and not self._multi_lap_done:
                self._multi_lap_done = True
        self._prev_ptr_value = ptr_value
        if self._multi_lap_done:
            cls["multi_lap_observed"] = True

        if self._pending_backward_wrap and raw["lq_redirect_valid"] == 1 and matches:
            cls["wrap_backward_observed"] = True
            self._pending_backward_wrap = False

        if transition is not None:
            if int(snapshot.redirect[0]):
                cls["cancel_scope"] = transition.cancel_scope
                if transition.rob_wrap:
                    cls["rob_wrap_redirect"] = True
                if transition.same_dispatch_cancelled:
                    cls["redirect_same_dispatch_cancelled"] = True
                if int(snapshot.ldin_valid_mask):
                    cls["race_event"] = "wb_redirect"
                elif int(snapshot.enq_valid_mask):
                    cls["race_event"] = "dispatch_redirect"
                if transition.redirect_excluded_completed:
                    cls["release_prefix_pattern"] = "redirect_excluded"
                tick = self._seq
                if self._last_redirect_tick is not None and tick - self._last_redirect_tick <= 1:
                    self._redirect_cluster += 1
                else:
                    self._redirect_cluster = 1
                self._last_redirect_tick = tick
                if self._redirect_cluster == 1:
                    cls["recover_kind"] = "single"
                elif self._redirect_cluster == 2:
                    cls["recover_kind"] = "adjacent"
                else:
                    cls["recover_kind"] = "continuous"
                cls["recover_phase"] = "n_capture_stall"
                self._recovery_active = True
                self._recovery_age = 0
                self._redirect_seen_in_scenario = True
                if transition.live_before > 0 and (
                    (self.abs_enq // LQ_SLOT_COUNT) != (self.abs_deq // LQ_SLOT_COUNT)
                ):
                    cls["recover_tail_class"] = "cross_physical_zero"
                if transition.recovered_interval:
                    cls["interval_closure"] = "recovered"
                if transition.pending_cancel_revive:
                    self._pending_cancel_revive_uids = set(transition.pending_cancel_revive)
                self._canceled_uids.update(transition.cancel_uids)
                live_after_cancel = {
                    slot.uid for slot in self.slots.values() if slot.uid not in transition.cancel_uids
                }
                self._survivor_uids.update(live_after_cancel)
            if transition.suppressed_head_uid is not None:
                self._head_block_uid = transition.suppressed_head_uid
                self._head_block_edges = 0
                self._head_block_done = False
            if (
                transition.legal_head_uid is not None
                and not deq_valid
                and transition.legal_head_uid not in transition.published_uids
                and "timing_phase_event" not in cls
            ):
                cls["timing_phase_event"] = "same_cycle_wb_not_zero_latency"
            if transition.non_head_completion_while_head_incomplete:
                cls["young_completed_blocked"] = True
                if "release_prefix_pattern" not in cls:
                    cls["release_prefix_pattern"] = "ooo_young_blocked"
            if transition.pattern and (
                "release_prefix_pattern" not in cls or transition.pattern == "redirect_excluded"
            ):
                cls["release_prefix_pattern"] = transition.pattern
            if transition.capacity_event:
                cls["capacity_event"] = transition.capacity_event
                self._capacity_event_seen = True
            if transition.tail_class:
                cls["recover_tail_class"] = transition.tail_class
            if transition.backward_wrap:
                self._pending_backward_wrap = True
            if transition.reuse_uids:
                self._reuse_pending.update(transition.reuse_uids)
                self._reuse_serial_by_uid.update(transition.reuse_serial_by_uid)
                if self._redirect_seen_in_scenario:
                    cls["race_event"] = "reuse_after_recover"
            if transition.new_alloc_uids:
                self._post_reset_uids.update(transition.new_alloc_uids)
            for uid in transition.legal_completed_uids:
                self._completion_counts[uid] = self._completion_counts.get(uid, 0) + 1
                self._post_reset_completed_uids.add(uid)
            for uid in transition.suppressed_uids:
                self._suppressed_counts[uid] = self._suppressed_counts.get(uid, 0) + 1
                if self._suppressed_counts[uid] >= 2:
                    cls["suppress_repeat_ge2"] = True
            if transition.recovered_interval:
                cls["interval_closure"] = "recovered"
            if transition.same_dispatch_cancelled:
                cls["redirect_same_dispatch_cancelled"] = True

        if self._head_block_uid is not None and not self._head_block_done:
            if deq_valid or not matches:
                self._head_block_uid = None
                self._head_block_edges = 0
            else:
                self._head_block_edges += 1
                if self._head_block_edges >= 3:
                    cls["head_blocked_ge3"] = True
                    self._head_block_done = True

        if self._recovery_active and not int(snapshot.redirect[0]):
            self._recovery_age += 1
            if raw["lq_redirect_valid"] == 1:
                cls["recover_phase"] = "n2_rewind_redirect"
            elif self._prev_stall == 1 and raw["lq_recover_stall"] == 0:
                cls["recover_phase"] = "n3_stall_release"
                cls["recover_stall_released"] = True
                self._recovery_active = False
            elif self._recovery_age == 1 and raw["lq_recover_stall"] == 1:
                cls["recover_phase"] = "n1_capture_count"

        if (
            self._prev_stall == 1
            and raw["lq_recover_stall"] == 0
            and not int(snapshot.redirect[0])
            and "recover_stall_released" not in cls
        ):
            cls["recover_stall_released"] = True

        if self._reuse_pending:
            live_uids = {slot.uid for slot in self.slots.values()}
            for uid in list(self._reuse_pending):
                if uid not in live_uids:
                    self._reuse_pending.discard(uid)
                    continue
                if self._completion_counts.get(uid, 0) == 0:
                    cls["reuse_stage"] = "before_new_wb_no_release"
                    cls["race_reuse_no_release_before_wb"] = True
                else:
                    self._reuse_pending.discard(uid)

        if all_idle_inputs:
            if self.prepared > 0 or self._prepared_slots:
                cls["idle_context"] = "prepared_release"
            elif (
                self._recovery_active
                or self.last_cycle_redirect
                or self.last_last_cycle_redirect
                or raw["lq_recover_stall"] == 1
                or raw["lq_redirect_valid"] == 1
            ):
                cls["idle_context"] = "recovering"
            elif self.slots:
                cls["idle_context"] = "occupied"
            else:
                cls["idle_context"] = "empty"
            if (
                matches
                and not deq_valid
                and raw["lq_redirect_valid"] == 0
                and self.prepared == 0
                and not self._recovery_active
            ):
                self._idle_stable_edges += 1
                if self._idle_stable_edges >= 2:
                    cls["idle_drain_stable"] = True
            else:
                self._idle_stable_edges = 0
        else:
            self._idle_stable_edges = 0

        if self._activity_seen and self._invariant_balanced():
            cls["race_ledger_balanced"] = True
            if self._capacity_event_seen:
                cls["capacity_ledger_balanced"] = True

        self._prev_deq_valid = raw["lq_deq_valid"]
        self._prev_stall = raw["lq_recover_stall"]
        if transition is not None:
            self._pending_expected = dict(transition.expected)
            self._last_transition = transition
            self._activity_seen = True
        return cls
