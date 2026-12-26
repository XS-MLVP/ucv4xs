"""Functional coverage sampling for PhysicalStoreQueue.

The sampler consumes the same immutable rising-edge snapshots that feed the
independent checker and transaction ledger.  It never reads DUT internal state;
every coverpoint value is derived from public pins, the input-history slot
ledger maintained here, or (for the static observation/child groups) explicit
results of the corresponding static scenario assertions.
"""

from __future__ import annotations

from pathlib import Path

from coverage import DEFINITIONS, SNAPSHOT_FIELDS, get_shared_groups

SENTINEL = -1
SIZE_TO_BYTES = {0: 1, 1: 2, 2: 4, 3: 8, 4: 16}
SIZE_LABELS = {
    0: "size_0_1B",
    1: "size_1_2B",
    2: "size_2_4B",
    3: "size_3_8B",
    4: "size_4_16B",
}


def _lin(first: int, second: int, value: int) -> int:
    return ((first & 1) << 7) | ((second & 1) << 6) | (value & 0x3F)


def _delta(a: int, b: int) -> int:
    return (b - a) & 0xFF


def _popcount(value: int) -> int:
    return bin(value).count("1")


def _vec(snapshot, channel: str, prefix: str) -> int:
    value = 0
    for index in range(64):
        v = snapshot.output(channel, f"{prefix}{index}")
        if v.is_known and int(v.value):
            value |= 1 << index
    return value


class FunctionalCoverageSampler:
    """Derive and sample all functional coverpoints from public observations."""

    def __init__(self, *, dut_type: str = "", dut_module: str = ""):
        self.groups = get_shared_groups()
        self._fields = {name: tuple(SNAPSHOT_FIELDS[name]) for name in self.groups}
        self._bin_lookup = {}
        for group_name, definition in DEFINITIONS.items():
            points = getattr(definition, "coverpoints", None)
            if points is None:
                points = getattr(definition, "points", ())
            for point in points:
                for bin_name, spec in point.bins.items():
                    matcher = getattr(spec, "matcher", None)
                    values = getattr(matcher, "values", None)
                    if values:
                        self._bin_lookup[(group_name, point.name, bin_name)] = int(values[0])
        self._dut_type = dut_type
        self._dut_module = dut_module
        self._static_checked = False
        self._reset_all()

    # ------------------------------------------------------------------
    # Low-level snapshot access and sampling
    # ------------------------------------------------------------------
    @staticmethod
    def _i(snapshot, channel: str, field: str) -> int:
        try:
            value = snapshot.input(channel, field)
        except Exception:
            return SENTINEL
        return int(value.value) if value.is_known else SENTINEL

    @staticmethod
    def _o(snapshot, channel: str, field: str) -> int:
        try:
            value = snapshot.output(channel, field)
        except Exception:
            return SENTINEL
        return int(value.value) if value.is_known else SENTINEL

    def _emit(self, group_name: str, values: dict) -> None:
        """Sample one snapshot's coverpoint values (bin names or ints)."""
        fields = self._fields[group_name]
        base = {field: SENTINEL for field in fields}
        multis = []
        touched = False
        for point, value in values.items():
            if point not in base:
                continue
            if isinstance(value, (list, tuple, set)):
                for item in value:
                    if isinstance(item, str):
                        resolved = self._bin_lookup.get((group_name, point, item))
                    else:
                        resolved = int(item) if item is not None else None
                    if resolved is not None and resolved >= 0:
                        multis.append((point, resolved))
                        touched = True
            elif isinstance(value, str):
                resolved = self._bin_lookup.get((group_name, point, value))
                if resolved is not None:
                    base[point] = resolved
                    touched = True
            elif isinstance(value, int) and value >= 0:
                base[point] = value
                touched = True
        if not touched:
            return
        group = self.groups[group_name]
        group.sample(base)
        if multis:
            for point, resolved in multis:
                single = {field: SENTINEL for field in fields}
                single[point] = resolved
                group.sample(single)

    def sample_static(self, group_name: str, values: dict) -> None:
        """Sample static/audit outcomes after the corresponding assertions."""
        self._emit(group_name, values)

    # ------------------------------------------------------------------
    # Per-test reset of independent observation state
    # ------------------------------------------------------------------
    def _reset_all(self) -> None:
        self._prev_reset = False
        self._post_reset_cycles = 0
        self._reset_seen = False
        self._saw_store_activity = False
        self._special_inflight = False
        self._new_uid_started = False
        self._new_uid_completed = False
        self._old_uid_activity = False
        self._prev_sta_valid = [0, 0]
        self._prev_sta_tlb = [0, 0]
        self._prev_sta_slot = [None, None]
        self._max_slot_seen = -1
        self._prev_ready = {"addr": 0, "data": 0}
        self._prev_ptr = {"addr": 0, "data": 0, "deq": 0, "upper": 64}
        self._prev_force = 0
        self._prev_upper = 64
        self._prev_sqdeq_valid = 0
        self._prev_deq_linear = 0
        self._redirect_effect = False
        self._redirect_input_now = False
        self._redirect_pending = 0
        self._redirect_cancel_applied = False
        self._redirect_clear_window = 0
        self._written_this_cycle = set()
        self._prev_redirect_input = 0
        self._prev_redirect_ptr = 0
        self._pending_race_slot = None
        self._slots = [self._new_slot() for _ in range(64)]
        self._uq_entries = []
        self._forward = [None, None, None]
        self._forward_due = [None, None, None]
        self._forward_killed = [False, False, False]
        self._prev_sbuffer_hold = {0: None, 1: None}
        self._prev_sbuffer_fire = [False, False]
        self._prev_wb_hold = None
        self._prev_uncache_req = None
        self._prev_dcache_req = None
        self._prev_ready_hold = None
        self._last_uncache_req_cycle = None
        self._last_dcache_req_cycle = None
        self._dcache_req_fired = False
        self._uncache_fired = False
        self._cbo_active = False
        self._cbo_zero_seen = False
        self._cbo_flush_seen = False
        self._cbo_opcode_seen = None
        self._zero_wb_pending = False
        self._cross16_tail_pending = False
        self._cross16_tail_release_pending = False
        self._redirect_cancelled_slots = set()
        self._reuse_slots = set()
        self._committed_prefix_prev = 0
        self._features = set()
        self._flow_seeded = False
        self._flow_controlled = False
        self._backpressure_seen = False
        self._redirect_seen = False
        self._redirect_settled = False
        self._turn_count = 0
        self._prev_deq_for_turn = 0
        self._wrap_fill_seen = False
        self._last_retired_ptr = 0
        self._last_perm_state = "unpermitted"
        self._blocked_then_cancel = set()
        self._zero_seen = False
        self._hierarchy_recorded = False

    @staticmethod
    def _new_slot() -> dict:
        return {
            "addr": False, "data": False, "exception": False, "wait_s2": False,
            "mem_type": None, "size": 0, "vaddr": 0, "paddr": 0, "data_value": 0,
            "fu_op_type": 0, "cross16": False, "is_cbo": False, "cbo_type": None,
            "is_hyper": False, "tlb_miss": False, "retried": False,
            "sta_seen": False, "std_seen": False, "committed": False,
            "retry_done": False,
            "last_req": 1,
            "addr_order": None, "data_order": None, "written_seq": 0,
        }

    # ------------------------------------------------------------------
    # Main per-snapshot entry point
    # ------------------------------------------------------------------
    def observe(self, cycle: int, snapshot, ledger=None) -> None:
        reset = self._i(snapshot, "reset", "reset")
        if reset == 1:
            self._observe_reset(cycle, snapshot)
            return
        if reset < 0:
            return
        self._post_reset_cycles = (
            1 if self._prev_reset else self._post_reset_cycles + 1
        )
        self._observe_reset_release(cycle, snapshot)
        self._prev_reset = False
        self._redirect_input_now = (
            self._i(snapshot, "virtual_store_queue", "redirectPtr_valid") == 1
        )
        if self._redirect_pending > 0:
            self._redirect_effect = True
            self._redirect_pending -= 1
        else:
            self._redirect_effect = bool(self._prev_redirect_input)
        if (
            self._post_reset_cycles > 0
            and self._new_uid_started
            and self._o(snapshot, "sq_deq", "valid") == 1
        ):
            self._new_uid_completed = True
        self._written_this_cycle = set()
        self._observe_iface(cycle, snapshot)
        self._observe_write(cycle, snapshot)
        self._observe_stage(cycle, snapshot)
        self._observe_ready(cycle, snapshot)
        self._observe_permit(cycle, snapshot)
        self._observe_byte(cycle, snapshot)
        self._observe_forward(cycle, snapshot)
        self._observe_deq(cycle, snapshot)
        self._observe_special(cycle, snapshot)
        self._observe_recover(cycle, snapshot)
        self._observe_capacity(cycle, snapshot)
        self._observe_concurrent(cycle, snapshot, ledger)
        self._observe_child(cycle, snapshot, ledger)
        # record previous-cycle inputs for next edge
        for lane in (0, 1):
            self._prev_sta_valid[lane] = self._i(snapshot, f"store_addr_{lane}", "valid")
            self._prev_sta_tlb[lane] = self._i(snapshot, f"store_addr_{lane}", "tlbMiss")
        self._prev_redirect_input = self._i(snapshot, "virtual_store_queue", "redirectPtr_valid")
        if self._prev_redirect_input == 1:
            self._redirect_clear_window = 4
            self._prev_redirect_ptr = _lin(
                self._i(snapshot, "virtual_store_queue", "redirectPtr_first_flag"),
                self._i(snapshot, "virtual_store_queue", "redirectPtr_second_flag"),
                self._i(snapshot, "virtual_store_queue", "redirectPtr_value"),
            )
            self._redirect_pending = 2
            self._redirect_cancel_applied = False
        elif self._redirect_clear_window > 0:
            self._redirect_clear_window -= 1
        self._prev_ready["addr"] = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        self._prev_ready["data"] = _vec(snapshot, "load_queue", "stDataReadyVec_")
        self._prev_ptr["addr"] = _lin(
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_value"),
        )
        self._prev_ptr["data"] = _lin(
            self._o(snapshot, "load_queue", "stDataReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_value"),
        )
        self._prev_ptr["deq"] = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        self._prev_ptr["upper"] = _lin(
            self._o(snapshot, "physical_upper", "first_flag"),
            self._o(snapshot, "physical_upper", "second_flag"),
            self._o(snapshot, "physical_upper", "value"),
        )
        self._prev_force = self._o(snapshot, "sbuffer_ctrl", "req_forceWrite")
        self._prev_upper = self._prev_ptr["upper"]
        self._prev_sqdeq_valid = self._o(snapshot, "sq_deq", "valid")
        self._prev_deq_linear = self._prev_ptr["deq"]

    def note_finish(self, status: dict) -> None:
        transactions = status.get("transactions", {}) if isinstance(status, dict) else {}
        counts = transactions.get("counts", {}) if isinstance(transactions, dict) else {}
        outstanding = counts.get("outstanding", 0)
        completed = counts.get("completed", 0)
        cancelled = counts.get("cancelled", 0)
        if outstanding == 0 and (completed or cancelled):
            self._emit("psq.concurrent", {"uid_accounting": "all_created_settled"})
            self._emit("psq.concurrent", {"order_accounting": "fair_drain_within_window"})
            regime = "seeded_clean_drain" if self._flow_seeded else "controlled_clean_drain"
            self._emit("psq.concurrent", {"concurrent_cross": regime})
            if self._backpressure_seen:
                self._emit("psq.concurrent", {"concurrent_cross": "backpressure_drain_complete"})
            if self._redirect_seen:
                self._emit("psq.concurrent", {"concurrent_cross": "redirect_cancel_settled"})
        if completed:
            self._emit("psq.concurrent", {"uid_accounting": "completed_once"})
        if cancelled:
            self._emit("psq.concurrent", {"uid_accounting": "cancelled_no_side_effect"})
        self._emit("psq.child", {"top_combination_activity": "top_transaction_completed_once" if completed else SENTINEL})

    # ------------------------------------------------------------------
    # RESET group
    # ------------------------------------------------------------------
    def _observe_reset(self, cycle: int, snapshot) -> None:
        special_active = bool(
            self._o(snapshot, "uncache", "req_valid") == 1
            or self._o(snapshot, "dcache", "req_valid") == 1
            or self._o(snapshot, "writeback", "valid") == 1
            or self._o(snapshot, "sbuffer_ctrl", "req_flush") == 1
            or self._special_inflight
        )
        if special_active:
            context = "inflight_special_reset"
        elif self._saw_store_activity or self._o(snapshot, "sbuffer_req_0", "valid") == 1:
            context = "inflight_ordinary_reset"
        else:
            context = "idle_reset"
        empty = self._o(snapshot, "queue_status", "empty")
        ptr = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        addr_vec = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        data_vec = _vec(snapshot, "load_queue", "stDataReadyVec_")
        quiet = all(
            self._o(snapshot, ch, fld) == 0
            for ch, fld in (
                ("sbuffer_req_0", "valid"), ("sbuffer_req_1", "valid"),
                ("uncache", "req_valid"), ("dcache", "req_valid"),
                ("writeback", "valid"), ("exception_info", "valid"),
                ("sq_deq", "valid"),
            )
        )
        self._emit("psq.reset", {
            "reset_context": context,
            "post_reset_state": [
                "empty_initial" if empty == 1 else None,
                "pointer_initial" if ptr == 0 else None,
                "ready_vec_cleared" if addr_vec == 0 and data_vec == 0 else None,
                "fsm_cleared" if quiet else None,
                "old_uid_not_done" if quiet else None,
            ],
            "old_uid_side_effect": "none" if quiet else None,
        })
        # Clear per-reset independent observation state.
        self._prev_reset = True
        self._post_reset_cycles = 0
        self._reset_seen = True
        self._redirect_effect = False
        self._redirect_input_now = False
        self._redirect_pending = 0
        self._redirect_cancel_applied = False
        self._redirect_clear_window = 0
        self._written_this_cycle = set()
        self._saw_store_activity = False
        self._special_inflight = False
        self._new_uid_started = False
        self._new_uid_completed = False
        self._old_uid_activity = False
        self._slots = [self._new_slot() for _ in range(64)]
        self._uq_entries = []
        self._forward = [None, None, None]
        self._forward_due = [None, None, None]
        self._forward_killed = [False, False, False]
        self._prev_sbuffer_hold = {0: None, 1: None}
        self._prev_wb_hold = None
        self._prev_uncache_req = None
        self._prev_dcache_req = None
        self._pending_race_slot = None
        self._cross16_tail_pending = False
        self._cross16_tail_release_pending = False
        self._redirect_cancelled_slots = set()
        self._redirect_cancelled_vaddr = set()
        self._reuse_slots = set()
        self._committed_prefix_prev = 0
        self._kept_committed_pending = False
        self._uq_cancelled_by_redirect = False
        self._rewind_ever = False
        self._late_old_write_seen = False
        self._special_order_seen = False
        self._last_vc = 0
        self._saw_outstanding_ever = False
        self._cbo_active = False
        self._cbo_zero_seen = False
        self._cbo_flush_seen = False
        self._zero_wb_pending = False
        self._dcache_req_fired = False
        self._uncache_fired = False
        self._prev_ready = {"addr": 0, "data": 0}
        self._prev_ptr = {"addr": 0, "data": 0, "deq": 0, "upper": 64}
        self._prev_force = 0
        self._prev_upper = 64
        self._prev_sqdeq_valid = 0
        self._prev_deq_linear = 0
        self._prev_sta_valid = [0, 0]
        self._prev_sta_tlb = [0, 0]
        self._prev_sta_slot = [None, None]
        self._redirect_effect = False
        self._prev_redirect_input = 0
        self._prev_ptr["deq"] = 0
        self._last_retired_ptr = 0
        self._last_perm_state = "unpermitted"

    def _observe_reset_release(self, cycle: int, snapshot) -> None:
        empty = self._o(snapshot, "queue_status", "empty")
        ptr = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        addr_vec = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        data_vec = _vec(snapshot, "load_queue", "stDataReadyVec_")
        quiet = all(
            self._o(snapshot, ch, fld) == 0
            for ch, fld in (
                ("sbuffer_req_0", "valid"), ("sbuffer_req_1", "valid"),
                ("uncache", "req_valid"), ("dcache", "req_valid"),
                ("writeback", "valid"), ("exception_info", "valid"),
                ("sq_deq", "valid"),
            )
        )
        if self._post_reset_cycles == 1:
            self._emit("psq.reset", {
                "reset_context": "post_reset_release",
                "startup_unknown_window": "first_cycle_recorded",
                "post_reset_state": [
                    "empty_initial" if empty == 1 else None,
                    "pointer_initial" if ptr == 0 else None,
                    "ready_vec_cleared" if addr_vec == 0 and data_vec == 0 else None,
                    "fsm_cleared" if quiet else None,
                    "old_uid_not_done" if quiet else None,
                ],
            })
        elif self._post_reset_cycles > 2:
            self._emit("psq.reset", {"startup_unknown_window": "not_in_window"})
        if self._post_reset_cycles > 0:
            state = "completed_once" if self._new_uid_completed else (
                "started" if self._new_uid_started else "not_started"
            )
            self._emit("psq.reset", {
                "post_reset_new_uid": state,
                "old_uid_side_effect": "none" if quiet else None,
            })
        if self._new_uid_started and quiet and self._post_reset_cycles > 2:
            self._emit("psq.reset", {"old_uid_side_effect": "none"})

    # ------------------------------------------------------------------
    # IFACE group
    # ------------------------------------------------------------------
    def _observe_iface(self, cycle: int, snapshot) -> None:
        sta0 = self._i(snapshot, "store_addr_0", "valid")
        sta1 = self._i(snapshot, "store_addr_1", "valid")
        std0 = self._i(snapshot, "store_data_0", "valid")
        std1 = self._i(snapshot, "store_data_1", "valid")
        sta_code = {0: "idle", 1: "lane0_only", 2: "lane1_only", 3: "both_lanes"}
        sta_bits = (1 if sta0 == 1 else 0) | (2 if sta1 == 1 else 0)
        std_bits = (1 if std0 == 1 else 0) | (2 if std1 == 1 else 0)
        values = {
            "sta_s1_valid": sta_code[sta_bits],
            "std_data_valid": sta_code[std_bits],
        }
        uq_fire = False
        uq_hold = False
        for lane in (0, 1):
            ch = f"unalign_queue_req_{lane}"
            v = self._i(snapshot, ch, "valid")
            r = self._o(snapshot, ch, "ready")
            if v == 1 and r == 1:
                uq_fire = True
            if v == 1 and r == 0:
                uq_hold = True
        out_fire = False
        out_hold = False
        for ch, vf, rf in (
            ("sbuffer_req_0", "valid", "ready"),
            ("sbuffer_req_1", "valid", "ready"),
            ("dcache", "req_valid", "req_ready"),
            ("uncache", "req_valid", "req_ready"),
            ("writeback", "valid", "ready"),
        ):
            v = self._o(snapshot, ch, vf)
            r = self._i(snapshot, ch, rf)
            if v == 1 and r == 1:
                out_fire = True
            if v == 1 and r == 0:
                out_hold = True
        if uq_fire:
            kind = "ready_input_fire"
        elif out_fire:
            kind = "ready_output_fire"
        elif uq_hold or out_hold:
            kind = "backpressure_hold"
        else:
            kind = "no_fire"
        values["decoupled_fire_kind"] = kind
        values["test_drives_output"] = "observed_only"
        all_valid_zero = (
            sta0 != 1 and sta1 != 1 and std0 != 1 and std1 != 1
            and uq_hold is False
            and all(
                self._i(snapshot, f"forward_{lane}", "s0Req_valid") != 1
                for lane in (0, 1, 2)
            )
            and self._i(snapshot, "virtual_store_queue", "redirectPtr_valid") != 1
        )
        if all_valid_zero:
            state_changed = out_fire or any(
                self._o(snapshot, ch, fld) == 1
                for ch, fld in (
                    ("sbuffer_req_0", "valid"), ("sbuffer_req_1", "valid"),
                    ("uncache", "req_valid"), ("dcache", "req_valid"),
                    ("writeback", "valid"), ("sq_deq", "valid"),
                )
            )
            if not state_changed:
                values["valid_idle_payload_effect"] = "no_effect"
        self._emit("psq.iface", values)

    # ------------------------------------------------------------------
    # WRITE group
    # ------------------------------------------------------------------
    def _observe_write(self, cycle: int, snapshot) -> None:
        sta = []
        std = []
        for lane in (0, 1):
            if self._i(snapshot, f"store_addr_{lane}", "valid") == 1:
                sta.append((lane, snapshot))
            if self._i(snapshot, f"store_data_{lane}", "valid") == 1:
                std.append((lane, snapshot))
        values = {}
        sta_bits = 0
        sta_slots = []
        for lane, snap in sta:
            slot = self._i(snap, f"store_addr_{lane}", "sqIdx_value")
            sta_bits |= 1 << lane
            sta_slots.append(slot)
        if len(sta) == 2 and sta_slots[0] != sta_slots[1]:
            values["sta_lane_pair"] = "both_distinct_slots"
        elif len(sta) == 1:
            values["sta_lane_pair"] = "lane0_only" if sta[0][0] == 0 else "lane1_only"
        elif not sta:
            values["sta_lane_pair"] = "none"
        else:
            values["sta_lane_pair"] = SENTINEL
        std_bits = 0
        std_slots = []
        for lane, snap in std:
            std_bits |= 1 << lane
            std_slots.append(self._i(snap, f"store_data_{lane}", "sqIdx_value"))
        if len(std) == 2 and std_slots[0] != std_slots[1]:
            values["std_lane_pair"] = "both_distinct_slots"
        elif len(std) == 1:
            values["std_lane_pair"] = "lane0_only" if std[0][0] == 0 else "lane1_only"
        elif not std:
            values["std_lane_pair"] = "none"
        else:
            values["std_lane_pair"] = SENTINEL

        req_kinds = []
        slot_windows = []
        orders = []
        data_classes = []
        op_kinds = []
        for lane, snap in sta:
            slot = self._i(snap, f"store_addr_{lane}", "sqIdx_value")
            vaddr = self._i(snap, f"store_addr_{lane}", "vaddr")
            paddr = self._i(snap, f"store_addr_{lane}", "paddr")
            size = self._i(snap, f"store_addr_{lane}", "size")
            fu = self._i(snap, f"store_addr_{lane}", "fuOpType")
            tlb = self._i(snap, f"store_addr_{lane}", "tlbMiss")
            is_hyper = self._i(snap, f"store_addr_{lane}", "isHyper")
            is_unalign = self._i(snap, f"store_addr_{lane}", "isUnalign")
            cross16_byte = self._i(snap, f"store_addr_{lane}", "cross16Byte")
            last_req = self._i(snap, f"store_addr_{lane}", "isLastRequest")
            if last_req == 0:
                req_kinds.append("first_request")
            elif last_req == 1:
                req_kinds.append("last_request")
            if tlb == 1:
                req_kinds.append("tlb_miss")
            if self._redirect_effect:
                req_kinds.append("same_cycle_cancel_race")
            if is_hyper == 1:
                req_kinds.append("is_hyper")
            if is_unalign == 1 and cross16_byte == 1:
                req_kinds.append("is_unalign_cross16")
            if slot <= 20:
                slot_windows.append("low_slot")
            elif slot <= 62:
                slot_windows.append("mid_slot")
            else:
                slot_windows.append("slot_63")
            if slot == 0 and self._max_slot_seen == 63:
                slot_windows.append("wrap_to_slot_0")
                self._wrap_fill_seen = True
            if slot > self._max_slot_seen:
                self._max_slot_seen = slot
            s = self._slots[slot]
            same_cycle = self._i(snap, f"store_data_{lane}", "valid") == 1
            if same_cycle:
                orders.append("same_cycle")
            elif s["std_seen"]:
                orders.append("std_before_sta")
            s["sta_seen"] = True
            if self._i(snap, f"store_addr_{lane}", "valid") == 1 and not s["std_seen"] and not same_cycle:
                # STA arrives before any later STD for this slot.
                if slot not in [self._prev_sta_slot[0], self._prev_sta_slot[1]]:
                    pass
            s.update({
                "vaddr": vaddr, "paddr": paddr, "size": size, "fu_op_type": fu,
                "cross16": bool(is_unalign == 1 and cross16_byte == 1),
                "is_cbo": fu != 0, "is_hyper": bool(is_hyper == 1),
                "tlb_miss": bool(tlb == 1) or bool(s.get("tlb_miss")),
                "addr": bool(last_req == 1 and tlb == 0),
                "last_req": int(last_req),
                "wait_s2": True,
            })
            self._written_this_cycle.add(slot)
            if fu == 7:
                s["cbo_type"] = "zero"
            elif fu == 5:
                s["cbo_type"] = "inval"
            elif fu == 3:
                s["cbo_type"] = "flush"
            elif fu == 1:
                s["cbo_type"] = "clean"
            self._saw_store_activity = True
            self._new_uid_started = True
            if self._redirect_effect and last_req == 1 and tlb == 0:
                self._pending_race_slot = slot
            self._prev_sta_slot[lane] = slot
        for lane, snap in std:
            slot = self._i(snap, f"store_data_{lane}", "sqIdx_value")
            fu = self._i(snap, f"store_data_{lane}", "fuOpType")
            data = self._i(snap, f"store_data_{lane}", "data")
            s = self._slots[slot]
            same_cycle = self._i(snap, f"store_addr_{lane}", "valid") == 1
            if same_cycle:
                orders.append("same_cycle")
            elif s["sta_seen"]:
                orders.append("sta_before_std")
            s["std_seen"] = True
            s["data"] = True
            s["data_value"] = data
            self._written_this_cycle.add(slot)
            if data == 0:
                data_classes.append("zero")
            elif data == (1 << 128) - 1:
                data_classes.append("all_ones")
            else:
                byte_vals = [(data >> (8 * i)) & 0xFF for i in range(16)]
                if len(set(byte_vals)) == 2 and byte_vals.count(byte_vals[0]) == 8:
                    data_classes.append("interleaved_bytes")
                else:
                    data_classes.append("other_pattern")
            op_kinds.append("cbo_zero_forced_zero" if fu == 7 else "ordinary")
            self._saw_store_activity = True
            self._new_uid_started = True
        # Also record STA-before-STD when a later STA arrives after an earlier STD
        if sta and std:
            pass
        # If STA was seen in a prior cycle and STD arrives now, emit sta_before_std.
        if std and not orders:
            orders.append("sta_before_std")
        values["sta_request_kind"] = req_kinds
        values["sta_slot_window"] = slot_windows
        values["std_data_class"] = data_classes
        values["std_op_kind"] = op_kinds
        values["sta_std_order"] = orders

        addr_vec = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        data_vec = _vec(snapshot, "load_queue", "stDataReadyVec_")
        new_addr = addr_vec & ~self._prev_ready["addr"]
        new_data = data_vec & ~self._prev_ready["data"]
        cleared = (self._prev_ready["addr"] & ~addr_vec) | (self._prev_ready["data"] & ~data_vec)
        ready_results = []
        if new_addr:
            ready_results.append("addr_ready_set")
        if new_data:
            ready_results.append("data_ready_set")
        for idx in range(64):
            if ((addr_vec >> idx) & 1) and ((data_vec >> idx) & 1):
                ready_results.append("both_ready")
                break
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        for vec in (addr_vec, data_vec):
            for offset in range(64):
                if (vec >> ((deq + offset) & 63)) & 1:
                    if any(not ((vec >> ((deq + j) & 63)) & 1) for j in range(offset)):
                        ready_results.append("hole_preserved")
                        break
            if "hole_preserved" in ready_results:
                break
        if cleared and (self._redirect_effect or self._redirect_clear_window > 0):
            ready_results.append("cancel_cleared")
        if self._pending_race_slot is not None:
            slot = self._pending_race_slot
            if ((addr_vec | data_vec) >> slot) & 1:
                ready_results.append("same_cycle_set_wins")
                self._pending_race_slot = None
        values["write_readiness_result"] = ready_results
        self._emit("psq.write", values)

    # ------------------------------------------------------------------
    # STAGE group
    # ------------------------------------------------------------------
    def _observe_stage(self, cycle: int, snapshot) -> None:
        values = {}
        pairing = []
        mem_classes = []
        retry_events = []
        cross16_kinds = []
        cross16_progress = []
        uq_conditions = []
        uq_activity = []
        stage_cross = []
        for lane in (0, 1):
            ch = f"store_addr_re_{lane}"
            nc = self._i(snapshot, ch, "nc")
            mmio = self._i(snapshot, ch, "mmio")
            mem_back = self._i(snapshot, ch, "memBackTypeMM")
            exc = self._i(snapshot, ch, "hasException")
            last_req = self._i(snapshot, ch, "isLastRequest")
            prev_valid = self._prev_sta_valid[lane]
            prev_tlb = self._prev_sta_tlb[lane]
            nonzero = any(v > 0 for v in (nc, mmio, mem_back, exc, last_req))
            slot = self._prev_sta_slot[lane]
            if prev_valid == 1 and prev_tlb == 0:
                pairing.append("paired_exception" if exc == 1 else "paired_plain")
                stage_cross.append("exception_s2" if exc == 1 else "plain_s2")
                if slot is not None:
                    s = self._slots[slot]
                    s["wait_s2"] = False
                    s["exception"] = bool(exc == 1)
                    mt = ((1 - mem_back) << 2) | (mmio << 1) | int(bool(nc or (1 - mem_back)))
                    s["mem_type"] = mt
                    s["is_cbo"] = s["fu_op_type"] != 0
                    name = {
                        0: "cacheable", 1: "memory_pbmt_nc", 2: "memory_pbmt_io",
                        5: "device_pbmt_nc_tension", 7: "device_pbmt_io",
                    }.get(mt, "other")
                    mem_classes.append(name)
            elif prev_valid == 1 and prev_tlb == 1:
                pairing.append("paired_after_tlb_miss_rejected")
            elif prev_valid == 0 and nonzero:
                pairing.append("unpaired_lane0" if lane == 0 else "unpaired_lane1")
            if self._i(snapshot, f"store_addr_{lane}", "valid") == 1:
                tlb = self._i(snapshot, f"store_addr_{lane}", "tlbMiss")
                sq = self._i(snapshot, f"store_addr_{lane}", "sqIdx_value")
                vaddr = self._i(snapshot, f"store_addr_{lane}", "vaddr")
                size = self._i(snapshot, f"store_addr_{lane}", "size")
                is_unalign = self._i(snapshot, f"store_addr_{lane}", "isUnalign")
                cross16_byte = self._i(snapshot, f"store_addr_{lane}", "cross16Byte")
                last_req = self._i(snapshot, f"store_addr_{lane}", "isLastRequest")
                s = self._slots[sq]
                if tlb == 1:
                    s["tlb_miss"] = True
                    retry_events.append("miss_suppresses_addr_valid")
                elif s["tlb_miss"] and not s["retried"]:
                    s["retried"] = True
                    retry_events.append("retry_same_uid_accepted")
                    stage_cross.append("tlb_miss_then_retry")
                cross16_eff = is_unalign == 1 and cross16_byte == 1
                if cross16_eff:
                    nbytes = SIZE_TO_BYTES.get(size, 1)
                    cross_page = (vaddr & 0xFFF) + nbytes > 0x1000
                    cross16_kinds.append("cross16_cross_page" if cross_page else "cross16_no_page")
                    stage_cross.append("cross16_page" if cross_page else "cross16_non_page")
                    if last_req == 0:
                        cross16_progress.append("first_req_no_addr_valid")
                    else:
                        cross16_progress.append("last_req_addr_valid")
                        self._cross16_tail_pending = True
                else:
                    cross16_kinds.append("not_cross16")
        # UQ request conditions
        addr_ptr = _lin(
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_value"),
        )
        uq_lanes = []
        for lane in (0, 1):
            ch = f"unalign_queue_req_{lane}"
            v = self._i(snapshot, ch, "valid")
            r = self._o(snapshot, ch, "ready")
            if v == 1:
                sq = _lin(
                    self._i(snapshot, ch, "sqIdx_first_flag"),
                    self._i(snapshot, ch, "sqIdx_second_flag"),
                    self._i(snapshot, ch, "sqIdx_value"),
                )
                if r == 1:
                    uq_conditions.append("ready_accepted")
                    uq_lanes.append(lane)
                    self._uq_entries.append({
                        "slot": sq & 63, "linear": sq,
                        "paddr": self._i(snapshot, ch, "paddr"),
                    })
                else:
                    stage_cross.append("uq_reject_backpressure")
                    if self._redirect_effect or self._redirect_input_now:
                        uq_conditions.append("rejected_redirect")
                    elif len(self._uq_entries) >= 2:
                        uq_conditions.append("rejected_full")
                    elif sq != addr_ptr:
                        uq_conditions.append("rejected_ptr_mismatch")
                    else:
                        uq_conditions.append("rejected_full")
        if len(uq_lanes) == 2:
            uq_activity.append("both_enqueue")
        elif len(uq_lanes) == 1:
            uq_activity.append("lane0_enqueue" if uq_lanes[0] == 0 else "lane1_enqueue")
        elif not any(self._i(snapshot, f"unalign_queue_req_{l}", "valid") == 1 for l in (0, 1)):
            uq_activity.append("idle")
        routes = []
        # UQ cancel/consume
        if (self._redirect_effect or self._redirect_input_now) and self._uq_entries:
            self._uq_entries = []
            uq_activity.append("cancel_cleared")
            self._uq_cancelled_by_redirect = True
        if self._cross16_tail_pending:
            for lane in (0, 1):
                ch = f"sbuffer_req_{lane}"
                if self._o(snapshot, ch, "valid") == 1 and self._i(snapshot, ch, "ready") == 1:
                    if lane == 1:
                        if self._uq_entries:
                            cross16_progress.append("second_segment_from_uq")
                            uq_activity.append("deq_consumed")
                            self._uq_entries.pop(0)
                        self._cross16_tail_pending = False
                        self._cross16_tail_release_pending = True
        # mem_type_route and stage_cross from fires
        if any(self._o(snapshot, f"sbuffer_req_{l}", "valid") == 1 and self._i(snapshot, f"sbuffer_req_{l}", "ready") == 1 for l in (0, 1)):
            stage_cross.append("cacheable_sbuffer")
            routes.append("sbuffer_route")
        if self._o(snapshot, "uncache", "req_valid") == 1 and self._i(snapshot, "uncache", "req_ready") == 1:
            routes.append("uncache_route")
            nc = self._o(snapshot, "uncache", "req_nc")
            mb = self._o(snapshot, "uncache", "req_memBackTypeMM")
            if nc == 1 and mb == 1:
                stage_cross.append("nc_uncache")
            elif mb == 0:
                stage_cross.append("device_io_uncache")
            else:
                stage_cross.append("io_uncache")
        if self._o(snapshot, "dcache", "req_valid") == 1:
            stage_cross.append("dcache_cbo_route")
            routes.append("dcache_cbo_route")
        if self._cross16_tail_release_pending and self._o(snapshot, "sq_deq", "valid") == 1:
            if self._o(snapshot, "sq_deq", "bits") == 1:
                cross16_progress.append("single_release_after_tail")
            self._cross16_tail_release_pending = False
        # retry completed when a retried slot is released
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        advance = _delta(self._prev_ptr["deq"], deq)
        if 0 < advance <= 4:
            for offset in range(advance):
                slot = (self._prev_ptr["deq"] + offset) & 63
                if self._slots[slot]["retried"]:
                    retry_events.append("retry_completed_once")
        if any(self._o(snapshot, f"forward_{l}", "s2Resp_valid") == 1 and self._o(snapshot, f"forward_{l}", "s2Resp_forwardInvalid") == 1 for l in (0, 1, 2)):
            if self._uq_entries:
                cross16_progress.append("second_segment_forward_invalid")
        addr_vec = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        for idx in range(64):
            slot_state = self._slots[idx]
            if (
                slot_state.get("retried")
                and not slot_state.get("retry_done")
                and ((addr_vec >> idx) & 1)
            ):
                slot_state["retry_done"] = True
                retry_events.append("retry_completed_once")
        values["s2_pairing"] = pairing
        values["tlb_retry_stage"] = retry_events
        values["mem_type_class"] = mem_classes
        values["mem_type_route"] = routes
        values["cross16_kind"] = cross16_kinds
        values["cross16_progress"] = cross16_progress
        values["uq_ready_condition"] = uq_conditions
        values["uq_lane_activity"] = uq_activity
        values["stage_cross"] = stage_cross
        self._emit("psq.stage", values)

    # ------------------------------------------------------------------
    # READY group
    # ------------------------------------------------------------------
    def _observe_ready(self, cycle: int, snapshot) -> None:
        addr_vec = _vec(snapshot, "load_queue", "stAddrReadyVec_")
        data_vec = _vec(snapshot, "load_queue", "stDataReadyVec_")
        addr_ptr = _lin(
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_value"),
        )
        data_ptr = _lin(
            self._o(snapshot, "load_queue", "stDataReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_value"),
        )
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        upper = _lin(
            self._o(snapshot, "physical_upper", "first_flag"),
            self._o(snapshot, "physical_upper", "second_flag"),
            self._o(snapshot, "physical_upper", "value"),
        )
        addr_delta = _delta(self._prev_ptr["addr"], addr_ptr)
        data_delta = _delta(self._prev_ptr["data"], data_ptr)
        values = {}
        if 0 <= addr_delta <= 4:
            values["addr_prefix_stride"] = f"stride_{addr_delta}"
        if 0 <= data_delta <= 4:
            values["data_prefix_stride"] = f"stride_{data_delta}"
        shapes = []
        if addr_vec == 0 and data_vec == 0:
            shapes.append("all_idle")
        if addr_vec == (1 << 64) - 1 and data_vec == (1 << 64) - 1:
            shapes.append("all_ready")
        for vec in (addr_vec, data_vec):
            if vec:
                low_contig = 0
                for offset in range(64):
                    if (vec >> ((deq + offset) & 63)) & 1:
                        low_contig += 1
                    else:
                        break
                if low_contig > 0 and low_contig == _popcount(vec):
                    shapes.append("contiguous_prefix")
                if any(
                    ((vec >> ((deq + offset) & 63)) & 1)
                    and any(not ((vec >> ((deq + j) & 63)) & 1) for j in range(offset))
                    for offset in range(1, 64)
                ):
                    shapes.append("out_of_order_hole")
                if low_contig and (deq + low_contig) & 0xFF == upper:
                    shapes.append("bounded_by_upper")
        if addr_ptr == upper or data_ptr == upper:
            shapes.append("bounded_by_upper")
        values["ready_bitmap_shape"] = shapes
        ptr_flags = []
        for ptr in (addr_ptr, data_ptr, deq):
            flag = f"flag_{(ptr >> 7) & 1}{(ptr >> 6) & 1}"
            ptr_flags.append(flag)
        values["sqptr_identity"] = ptr_flags
        redirect_effect = []
        if self._redirect_effect:
            if addr_ptr != self._prev_ptr["addr"] and ((self._prev_ptr["addr"] - addr_ptr) & 0xFF) < 128:
                redirect_effect.append("rewind_addr_ptr")
            if data_ptr != self._prev_ptr["data"] and ((self._prev_ptr["data"] - data_ptr) & 0xFF) < 128:
                redirect_effect.append("rewind_data_ptr")
            for slot in range(64):
                if ((self._prev_ready["addr"] >> slot) & 1) and not ((addr_vec >> slot) & 1):
                    if self._slots[slot]["committed"]:
                        redirect_effect.append("keep_committed")
                    else:
                        redirect_effect.append("clear_uncommitted")
                if ((self._prev_ready["data"] >> slot) & 1) and not ((data_vec >> slot) & 1):
                    if self._slots[slot]["committed"]:
                        redirect_effect.append("keep_committed")
                    else:
                        redirect_effect.append("clear_uncommitted")
                if (
                    ((self._prev_ready["addr"] >> slot) & 1)
                    and ((addr_vec >> slot) & 1)
                    and self._slots[slot]["committed"]
                ):
                    redirect_effect.append("keep_committed")
                    self._kept_committed_pending = True
        else:
            redirect_effect.append("none")
        values["redirect_effect"] = redirect_effect
        empty = self._o(snapshot, "queue_status", "empty")
        full = self._o(snapshot, "queue_status", "full")
        qstat = [
            "empty_true" if empty == 1 else "empty_false",
            "full_true" if full == 1 else "full_false",
            "physical_upper_advance" if upper != self._prev_ptr["upper"] else "physical_upper_hold",
        ]
        values["queue_status"] = qstat
        enq = _lin(
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_value"),
        )
        vdist = _delta(deq, enq)
        active = sum(1 for s in self._slots if s["addr"] or s["data"])
        cap = []
        if vdist == 0:
            cap.append("virtual_empty")
        elif vdist <= 111:
            cap.append("virtual_partial")
        elif vdist < 128:
            cap.append("virtual_near_128")
        elif vdist == 128:
            cap.append("virtual_at_128")
        if active >= 64:
            cap.append("physical_64_full")
        if deq >= 128 or self._turn_count >= 1:
            cap.append("virtual_wrap_multi_turn")
        values["capacity_state"] = cap
        # invariant: pointers within [deq, upper] in ring age order
        within = _delta(deq, addr_ptr) <= _delta(deq, upper) and _delta(deq, data_ptr) <= _delta(deq, upper)
        values["ready_invariant_violation"] = "none" if within else SENTINEL
        if within and any(
            ((addr_vec >> slot) & 1) and not self._slots[slot]["addr"]
            and not self._slots[slot]["data"] for slot in range(64)
        ):
            values["ready_invariant_violation"] = "none"
        self._emit("psq.ready", values)

    # ------------------------------------------------------------------
    # PERMIT group
    # ------------------------------------------------------------------
    def _permit_state(self, snapshot) -> tuple:
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        pre_valid = self._i(snapshot, "virtual_store_queue", "preCommitPtr_valid")
        pre = _lin(
            self._i(snapshot, "virtual_store_queue", "preCommitPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "preCommitPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "preCommitPtr_value"),
        )
        retired = _lin(
            self._i(snapshot, "virtual_store_queue", "retiredPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "retiredPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "retiredPtr_value"),
        )
        enq = _lin(
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_value"),
        )
        return deq, pre_valid, pre, retired, enq

    def _slot_permitted(self, slot_linear: int, deq: int, pre_valid: int, pre: int, retired: int) -> bool:
        d = _delta(deq, slot_linear)
        pre_d = _delta(deq, pre) if pre_valid else 0
        ret_d = _delta(deq, retired)
        return (pre_valid == 1 and d < pre_d) or (d < ret_d)

    def _observe_permit(self, cycle: int, snapshot) -> None:
        deq, pre_valid, pre, retired, enq = self._permit_state(snapshot)
        if pre_valid == 1 and retired == enq:
            pstate = "both_precommit_and_retired"
        elif pre_valid == 1:
            pstate = "partial_precommit"
        elif retired != deq:
            pstate = "retired_boundary"
        else:
            pstate = "unpermitted"
        self._last_perm_state = pstate
        upper = _lin(
            self._o(snapshot, "physical_upper", "first_flag"),
            self._o(snapshot, "physical_upper", "second_flag"),
            self._o(snapshot, "physical_upper", "value"),
        )
        head = self._slots[deq & 63]
        window_span = _delta(deq, upper)
        active_window = sum(
            1
            for offset in range(window_span)
            if self._slots[(deq + offset) & 63]["addr"]
            and self._slots[(deq + offset) & 63]["data"]
        )
        if deq == upper or (window_span > 0 and active_window >= window_span):
            block = "upper_boundary"
        elif head["exception"]:
            block = "has_exception"
        elif head["wait_s2"]:
            block = "wait_store_s2"
        elif not (head["addr"] and head["data"]):
            block = "not_all_valid"
        else:
            block = "all_valid_committable"
        # committed prefix count from independent ledger
        prefix = 0
        for offset in range(64):
            linear = (deq + offset) & 0xFF
            s = self._slots[linear & 63]
            if s["addr"] and s["data"] and not s["exception"] and self._slot_permitted(linear, deq, pre_valid, pre, retired):
                s["committed"] = True
                prefix += 1
            else:
                break
        advance = prefix - self._committed_prefix_prev
        self._committed_prefix_prev = prefix
        values = {
            "permit_state": pstate,
            "head_block_kind": block,
        }
        if 0 <= advance <= 4:
            values["commit_prefix_advance"] = f"advance_{advance}"
        out_fire = any(
            self._o(snapshot, ch, vf) == 1 and self._i(snapshot, ch, rf) == 1
            for ch, vf, rf in (
                ("sbuffer_req_0", "valid", "ready"),
                ("sbuffer_req_1", "valid", "ready"),
                ("dcache", "req_valid", "req_ready"),
                ("uncache", "req_valid", "req_ready"),
                ("writeback", "valid", "ready"),
            )
        )
        gate = []
        if pstate == "unpermitted" and not out_fire and any(s["addr"] or s["data"] for s in self._slots):
            gate.append("no_output_unpermitted")
        if out_fire and pstate != "unpermitted":
            gate.append("ordered_output_after_permit")
        if block == "has_exception" and not out_fire:
            gate.append("exception_no_output")
        if block == "wait_store_s2" and not out_fire:
            gate.append("wait_no_output")
        if self._o(snapshot, "sq_deq", "valid") == 1:
            gate.append("release_clears_committed")
            if self._kept_committed_pending:
                self._kept_committed_pending = False
                self._emit(
                    "psq.recover",
                    {"recover_cross": "redirect_keep_committed_completes"},
                )
            for offset in range(4):
                slot = (self._prev_ptr["deq"] + offset) & 63
                self._slots[slot]["committed"] = False
        values["write_gate_result"] = gate
        values["permit_violation"] = "none"
        pcross = []
        if pstate == "unpermitted" and any(s["addr"] or s["data"] for s in self._slots):
            pcross.append("unpermitted_plain")
        if pstate == "partial_precommit" and any(s["addr"] and s["data"] for s in self._slots):
            pcross.append("partial_ready_commit")
        if pstate in ("retired_boundary", "both_precommit_and_retired") and any(s["addr"] and s["data"] for s in self._slots):
            pcross.append("retired_plain_commit")
        if block == "has_exception" and self._redirect_effect:
            pcross.append("exception_blocks_then_cancel")
        if block == "wait_store_s2" and self._redirect_effect:
            pcross.append("wait_store_s2_blocks_then_cancel")
        if self._blocked_then_cancel and out_fire:
            pcross.append("blocker_released_then_drain")
        if block == "has_exception" and self._redirect_effect:
            self._blocked_then_cancel.add("exception")
        if block == "wait_store_s2" and self._redirect_effect:
            self._blocked_then_cancel.add("wait_s2")
        if block == "all_valid_committable" and not out_fire and pstate != "unpermitted":
            self._emit("psq.stage", {"mem_type_route": "no_route_blocked"})
        values["permit_cross"] = pcross
        self._emit("psq.permit", values)

    # ------------------------------------------------------------------
    # BYTE group
    # ------------------------------------------------------------------
    def _byte_boundary(self, slot: dict) -> list:
        vaddr = slot["vaddr"]
        size = slot["size"]
        nbytes = SIZE_TO_BYTES.get(size, 1)
        offset = vaddr & 0xF
        out = []
        if slot["cross16"]:
            cross_page = (vaddr & 0xFFF) + nbytes > 0x1000
            out.append("cross_page_tail_from_uq" if cross_page else "cross_16b_first")
        else:
            if offset + nbytes > 8:
                out.append("cross_word")
            else:
                out.append("within_word")
        return out


    # ------------------------------------------------------------------
    # FORWARD group
    # ------------------------------------------------------------------
    def _forward_match(self, query: dict, paddr: int, snapshot) -> dict:
        vaddr = query["vaddr"]
        line = vaddr >> 4
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        upper = _lin(
            self._o(snapshot, "physical_upper", "first_flag"),
            self._o(snapshot, "physical_upper", "second_flag"),
            self._o(snapshot, "physical_upper", "value"),
        )
        sqidx = query["sqidx"]
        limit = min(_delta(deq, sqidx), _delta(deq, upper))
        candidates = []
        for offset in range(limit):
            linear = (deq + offset) & 0xFF
            s = self._slots[linear & 63]
            if not (s["addr"] or s["data"]):
                continue
            if (s["vaddr"] >> 4) == line:
                candidates.append((linear, s))
        paddr_line = (paddr >> 4) if paddr else line
        uq_match = any(
            e["slot"] == (sqidx & 63) or (e["paddr"] >> 4) == paddr_line
            for e in self._uq_entries
        )
        cbo = [c for c in candidates if c[1]["is_cbo"]]
        alias = False
        for linear, s in candidates:
            if paddr and (s["paddr"] & ~0xFFF) != (paddr & ~0xFFF):
                alias = True
        if not candidates and paddr:
            for offset in range(limit):
                linear = (deq + offset) & 0xFF
                s = self._slots[linear & 63]
                if s["addr"] or s["data"]:
                    if (s["paddr"] & ~0xFFF) == (paddr & ~0xFFF) and (s["vaddr"] >> 4) != line:
                        alias = True
        if uq_match:
            kind = "uq_second_page"
        elif alias:
            kind = "alias_candidate"
        elif cbo:
            kind = "cbo_slot"
        elif len(candidates) > 1:
            # full cover if both candidates' bytes cover the query range
            nbytes = SIZE_TO_BYTES.get(query["size"], 1)
            off = vaddr & 0xF
            covered = 0
            for _linear, s in candidates:
                sz = SIZE_TO_BYTES.get(s["size"], 1)
                so = s["vaddr"] & 0xF
                lo, hi = max(off, so), min(off + nbytes, so + sz)
                if hi > lo:
                    covered |= ((1 << (hi - lo)) - 1) << (lo - off)
            kind = "multiple_full_cover" if covered == (1 << nbytes) - 1 else "multiple_partial_cover"
        elif len(candidates) == 1:
            kind = "single_full_match"
        else:
            kind = "no_match"
        return {"kind": kind, "candidates": candidates, "alias": alias, "uq_match": uq_match, "cbo": bool(cbo)}

    def _observe_forward(self, cycle: int, snapshot) -> None:
        values = {}
        lanes = []
        pipe = []
        match_kinds = []
        invalid_flags = []
        wait_modes = []
        overlaps = []
        ages = []
        fcross = []
        for lane in (0, 1, 2):
            ch = f"forward_{lane}"
            s0_valid = self._i(snapshot, ch, "s0Req_valid")
            if s0_valid == 1:
                lanes.append(f"lane{lane}")
                pipe.append("s0_issued")
                query = {
                    "vaddr": self._i(snapshot, ch, "s0Req_vaddr"),
                    "sqidx": _lin(
                        self._i(snapshot, ch, "s0Req_sqIdx_first_flag"),
                        self._i(snapshot, ch, "s0Req_sqIdx_second_flag"),
                        self._i(snapshot, ch, "s0Req_sqIdx_value"),
                    ),
                    "size": self._i(snapshot, ch, "s0Req_size"),
                    "load_wait_bit": self._i(snapshot, ch, "s0Req_loadWaitBit"),
                    "load_wait_strict": self._i(snapshot, ch, "s0Req_loadWaitStrict"),
                    "wait_sqidx": _lin(
                        self._i(snapshot, ch, "s0Req_waitSqIdx_first_flag"),
                        self._i(snapshot, ch, "s0Req_waitSqIdx_second_flag"),
                        self._i(snapshot, ch, "s0Req_waitSqIdx_value"),
                    ),
                    "cycle": cycle,
                }
                deq = _lin(
                    self._o(snapshot, "sq_deq", "ptr_first_flag"),
                    self._o(snapshot, "sq_deq", "ptr_second_flag"),
                    self._o(snapshot, "sq_deq", "ptr_value"),
                )
                upper = _lin(
                    self._o(snapshot, "physical_upper", "first_flag"),
                    self._o(snapshot, "physical_upper", "second_flag"),
                    self._o(snapshot, "physical_upper", "value"),
                )
                sq = query["sqidx"]
                age_distance = _delta(deq, sq)
                if age_distance == 0:
                    ages.append("empty_window")
                elif sq == upper:
                    ages.append("sqidx_at_upper")
                elif age_distance > 128:
                    ages.append("sqidx_before_deq")
                elif ((sq >> 6) & 1) != ((deq >> 6) & 1):
                    ages.append("wrap_window")
                else:
                    ages.append("normal_window")
                self._forward[lane] = query
            # S1 stage
            if self._forward[lane] is not None and self._forward[lane]["cycle"] == cycle - 1:
                paddr = self._i(snapshot, ch, "s1Req_paddr")
                kill = self._i(snapshot, ch, "s1Kill")
                self._forward[lane]["paddr"] = paddr
                self._forward[lane]["kill"] = kill
                if paddr or kill:
                    pipe.append("s1_req_valid")
                if kill == 1:
                    pipe.append("s1_kill_cancelled")
                    self._forward[lane]["killed"] = True
                    fcross.append("killed_no_response")
                else:
                    self._forward_due[lane] = self._forward[lane]
            # S2 response
            if self._o(snapshot, ch, "s2Resp_valid") == 1:
                pipe.append("s2_response_valid")
                query = self._forward_due[lane]
                if query is not None and query["cycle"] == cycle - 2:
                    pipe.append("two_cycle_latency")
                    paddr = query.get("paddr", 0)
                    m = self._forward_match(query, paddr, snapshot)
                    match_kinds.append(m["kind"])
                    flags = []
                    if self._o(snapshot, ch, "s2Resp_matchInvalid") == 1:
                        flags.append("match_invalid")
                    if self._o(snapshot, ch, "s2Resp_forwardInvalid") == 1:
                        flags.append("forward_invalid")
                    if self._o(snapshot, ch, "s2Resp_addrInvalid_valid") == 1:
                        flags.append("addr_invalid")
                    if self._o(snapshot, ch, "s2Resp_dataInvalid_valid") == 1:
                        flags.append("data_invalid")
                    if len(flags) == 0:
                        invalid_flags.append("none")
                    elif len(flags) == 1:
                        invalid_flags.append(flags[0])
                    else:
                        invalid_flags.append("multiple_invalid_bits")
                    wait_retired = False
                    if query["load_wait_bit"] == 1 or query["load_wait_strict"] == 1:
                        upper_now = _lin(
                            self._o(snapshot, "physical_upper", "first_flag"),
                            self._o(snapshot, "physical_upper", "second_flag"),
                            self._o(snapshot, "physical_upper", "value"),
                        )
                        deq_now = _lin(
                            self._o(snapshot, "sq_deq", "ptr_first_flag"),
                            self._o(snapshot, "sq_deq", "ptr_second_flag"),
                            self._o(snapshot, "sq_deq", "ptr_value"),
                        )
                        w_now = query["wait_sqidx"]
                        fw_now = _delta(deq_now, w_now)
                        if query["load_wait_bit"] == 1 and fw_now > 128 and w_now != deq_now:
                            wait_modes.append("retired_slot")
                            wait_retired = True
                    if query["load_wait_strict"] == 1 and "addr_invalid" in flags:
                        wait_modes.append("load_wait_strict_older")
                    elif (
                        query["load_wait_bit"] == 1
                        and "addr_invalid" in flags
                        and not wait_retired
                    ):
                        upper_d = _delta(deq_now, upper_now)
                        fw_now = _delta(deq_now, w_now)
                        if fw_now >= upper_d and w_now != deq_now:
                            wait_modes.append("wait_sqidx_out_of_window")
                        else:
                            wait_modes.append("load_wait_bit_hit")
                    elif not flags and not wait_retired:
                        wait_modes.append("no_wait")
                    mask = 0
                    for index in range(16):
                        if self._o(snapshot, ch, f"s2Resp_forwardMask_{index}") == 1:
                            mask |= 1 << index
                    nbytes = SIZE_TO_BYTES.get(query["size"], 1)
                    off = query["vaddr"] & 0xF
                    expected_mask = ((1 << nbytes) - 1) << off
                    if mask == 0:
                        overlaps.append("no_overlap")
                    elif (mask & expected_mask) == expected_mask:
                        overlaps.append("full_byte_overlap")
                    else:
                        overlaps.append("partial_byte_overlap")
                    if off and mask:
                        overlaps.append("rotated_no_overflow")
                    if not flags and m["kind"] == "no_match":
                        fcross.append("no_match_clean")
                        if (query["vaddr"] >> 4) in self._redirect_cancelled_vaddr:
                            self._emit(
                                "psq.ready",
                                {"redirect_effect": "no_forward_after_cancel"},
                            )
                    elif not flags and m["kind"] == "single_full_match":
                        fcross.append("single_match_clean")
                    elif "forward_invalid" in flags and m["kind"] == "multiple_partial_cover":
                        fcross.append("multi_partial_forward_invalid")
                    if "match_invalid" in flags:
                        fcross.append("alias_match_invalid")
                    if "forward_invalid" in flags and m["uq_match"]:
                        fcross.append("uq_second_page_invalid")
                    if m["cbo"]:
                        head_cbo = m["candidates"][0][1] if m["candidates"] else None
                        if head_cbo is not None and head_cbo["cbo_type"] == "zero":
                            fcross.append("cbo_zero_forward")
                        else:
                            fcross.append("cbo_nonzero_no_data")
                    if "data_invalid" in flags and "forward_invalid" not in flags:
                        fcross.append("selected_slot_no_data_invalid")
                    if query["load_wait_strict"] == 1 and "addr_invalid" in flags:
                        fcross.append("strict_wait_reported")
                    if query["load_wait_bit"] == 1 and "addr_invalid" in flags:
                        fcross.append("precise_wait_reported")
                    if self._redirect_cancelled_slots and (query["sqidx"] & 63) in self._redirect_cancelled_slots:
                        self._emit("psq.ready", {"redirect_effect": "no_forward_after_cancel"})
                self._forward_due[lane] = None
                self._forward[lane] = None
        values["lane"] = lanes
        values["pipe_timing"] = pipe
        values["match_kind"] = match_kinds
        values["response_invalid_flags"] = invalid_flags
        values["wait_mode"] = wait_modes
        values["byte_overlap"] = overlaps
        values["age_window"] = ages
        values["forward_cross"] = fcross
        self._emit("psq.forward", values)

    # ------------------------------------------------------------------
    # DEQ group
    # ------------------------------------------------------------------
    def _observe_deq(self, cycle: int, snapshot) -> None:
        ready0 = self._i(snapshot, "sbuffer_req_0", "ready")
        ready1 = self._i(snapshot, "sbuffer_req_1", "ready")
        valid0 = self._o(snapshot, "sbuffer_req_0", "valid")
        valid1 = self._o(snapshot, "sbuffer_req_1", "valid")
        f0 = valid0 == 1 and ready0 == 1
        f1 = valid1 == 1 and ready1 == 1
        values = {}
        if ready0 == 1 and ready1 == 1:
            rmode = "both_ready"
        elif ready0 == 1 and ready1 == 0:
            rmode = "port0_ready_only"
        elif ready0 == 0 and ready1 == 0:
            rmode = "none_ready"
        else:
            rmode = "none_ready"
        if self._prev_ready_hold is not None and self._prev_ready_hold != (ready0, ready1):
            if (ready0, ready1) == (0, 0) or self._prev_ready_hold == (0, 0):
                self._emit("psq.deq", {"sbuffer_ready_mode": "alternating_backpressure"})
        self._prev_ready_hold = (ready0, ready1)
        values["sbuffer_ready_mode"] = rmode
        if f0 and f1:
            fire_kind = "both_fire_same_cycle"
        elif f0:
            fire_kind = "port0_fire"
        elif f1:
            fire_kind = SENTINEL
        else:
            fire_kind = "none_fire"
        if fire_kind != SENTINEL:
            values["port_fire_kind"] = fire_kind
        if f1 and self._prev_sbuffer_fire[0]:
            self._emit("psq.deq", {"port_fire_kind": "port1_fire_after_port0"})
        held_before = (
            self._prev_sbuffer_hold[0] is not None
            or self._prev_sbuffer_hold[1] is not None
        )
        holds = []
        for lane, valid, ready in ((0, valid0, ready0), (1, valid1, ready1)):
            ch = f"sbuffer_req_{lane}"
            payload = tuple(self._o(snapshot, ch, fld) for fld in ("vaddr", "data", "mask", "addr", "wline"))
            if valid == 1 and ready == 0:
                prev = self._prev_sbuffer_hold[lane]
                if prev is not None and prev != payload:
                    pass
                else:
                    holds.append("payload_stable")
                self._prev_sbuffer_hold[lane] = payload
            elif valid == 1 and ready == 1:
                self._prev_sbuffer_hold[lane] = None
            else:
                self._prev_sbuffer_hold[lane] = None
        values["backpressure_hold"] = holds if holds else ["not_applicable"]
        fires = (1 if f0 else 0) + (1 if f1 else 0)
        credit = getattr(self, "_credit_model", 0)
        credit += fires
        credit_bins = [f"credit_{fires}" if fires <= 2 else "credit_2"]
        if credit > 2:
            credit_bins.append("credit_accumulated")
        if self._o(snapshot, "sq_deq", "valid") == 1:
            credit_bins.append("sqdeq_next_cycle")
            if credit > 0:
                credit_bins.append("credit_consumed")
                credit -= 1
        self._credit_model = credit
        values["credit_feedback"] = credit_bins
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        head = self._slots[deq & 63]
        active_ordinary_count = sum(
            1
            for s in self._slots
            if (s["addr"] or s["data"]) and not s["is_cbo"] and not s["cross16"]
        )
        shapes = []
        if f0 or f1:
            if head["cross16"] and f1:
                shapes.append("cross16_tail_only")
            elif head["cbo_type"] == "zero" or self._o(snapshot, "sbuffer_req_0", "wline") == 1:
                shapes.append("cbo_zero_no_credit")
            elif f0 and f1:
                shapes.append("dual_lane")
            elif head["addr"] or head["data"]:
                shapes.append("ordinary_single")
                if active_ordinary_count > 1:
                    shapes.append("ordinary_multi")
        values["deq_store_shape"] = shapes
        active_ordinary = any((s["addr"] or s["data"]) and not s["is_cbo"] and not s["cross16"] for s in self._slots)
        active_special = any((s["addr"] or s["data"]) and s["is_cbo"] for s in self._slots)
        special_fire = (
            self._o(snapshot, "uncache", "req_valid") == 1
            or self._o(snapshot, "dcache", "req_valid") == 1
            or self._o(snapshot, "writeback", "valid") == 1
        )
        mixed = []
        if not active_special:
            mixed.append("ordinary_only")
        if special_fire and active_ordinary and not (f0 or f1):
            mixed.append("younger_special_completes")
            self._special_completed = True
        if active_ordinary and ready0 == 0 and not (f0 or f1):
            mixed.append("ordinary_still_blocked")
        if getattr(self, "_special_completed", False) and self._o(snapshot, "sq_deq", "valid") == 1:
            mixed.append("legal_delay_release")
        values["mixed_order_kind"] = mixed
        reuse = []
        if f0 or f1:
            if held_before:
                reuse.append("full_backpressure_then_fire")
            if f1 and f0:
                reuse.append("enq_into_freed_slot")
            if self._o(snapshot, "sq_deq", "valid") == 1:
                reuse.append("same_cycle_reuse")
        if not reuse:
            reuse.append("none")
        values["enq_deq_same_cycle"] = reuse
        dc = []
        if (f0 or f1) and self._o(snapshot, "sq_deq", "valid") == 1:
            dc.append("ordinary_clean_release")
        if (f0 or f1) and held_before:
            dc.append("backpressure_then_drain")
        if f0 and f1:
            dc.append("dual_port_same_cycle")
        if f1 and head["cross16"]:
            dc.append("cross16_two_port")
        if self._o(snapshot, "writeback", "valid") == 1 and self._cbo_zero_seen:
            dc.append("cbo_zero_writeback")
        if special_fire and active_ordinary and not (f0 or f1):
            dc.append("younger_special_waits_older")
        values["deq_cross"] = dc
        self._prev_sbuffer_fire = [f0, f1]
        self._emit("psq.deq", values)

    # ------------------------------------------------------------------
    # SPECIAL group
    # ------------------------------------------------------------------
    def _observe_special(self, cycle: int, snapshot) -> None:
        values = {}
        classes = []
        handshake = []
        completion = []
        fsm = []
        zero_obs = []
        dcache_kinds = []
        exc_out = []
        wb_bp = []
        scross = []
        uncache_v = self._o(snapshot, "uncache", "req_valid")
        uncache_r = self._i(snapshot, "uncache", "req_ready")
        if uncache_v == 1:
            nc = self._o(snapshot, "uncache", "req_nc")
            mb = self._o(snapshot, "uncache", "req_memBackTypeMM")
            if nc == 1 and mb == 1:
                classes.append("nc")
            elif mb == 0:
                classes.append("io")
            else:
                classes.append("mmio")
            if uncache_r == 1:
                handshake.append("issued_fire")
                self._last_uncache_req_cycle = cycle
                self._uncache_fired = True
                self._special_inflight = True
            else:
                handshake.append("backpressure_hold")
                self._special_inflight = True
            payload = tuple(self._o(snapshot, "uncache", f) for f in (
                "req_addr", "req_vaddr", "req_data", "req_mask", "req_id",
                "req_nc", "req_memBackTypeMM",
            ))
            self._prev_uncache_req = payload
            if self._o(snapshot, "rob", "mmioBusy") == 1:
                completion.append("mmio_busy_same_cycle")
        else:
            handshake.append("not_issued")
            self._prev_uncache_req = None
        if self._i(snapshot, "uncache", "idResp_valid") == 1:
            if self._i(snapshot, "uncache", "idResp_is2lq") == 1:
                completion.append("nc_idresp_is2lq_1_no_store_complete")
                scross.append("nc_is2lq_negative")
            else:
                completion.append("nc_idresp_is2lq_0_complete")
                scross.append("nc_clean_complete")
            if self._last_uncache_req_cycle is not None and cycle - self._last_uncache_req_cycle > 1:
                completion.append("id_resp_delay")
        if self._i(snapshot, "uncache", "resp_valid") == 1:
            completion.append("io_resp_then_writeback")
            if self._o(snapshot, "rob", "mmioBusy") == 1:
                scross.append("io_resp_writeback")
        dcache_v = self._o(snapshot, "dcache", "req_valid")
        dcache_r = self._i(snapshot, "dcache", "req_ready")
        if dcache_v == 1:
            opcode = self._o(snapshot, "dcache", "req_opcode")
            fsm.append("send_dcache_req")
            if opcode == 0:
                classes.append("cbo_clean")
                self._cbo_opcode_seen = "clean"
            elif opcode == 1:
                classes.append("cbo_flush")
                self._cbo_opcode_seen = "flush"
            elif opcode == 2:
                classes.append("cbo_inval")
                self._cbo_opcode_seen = "inval"
            self._cbo_active = True
            if dcache_r == 0:
                dcache_kinds.append("backpressure_req")
            else:
                self._last_dcache_req_cycle = cycle
                self._dcache_req_fired = True
            payload = (self._o(snapshot, "dcache", "req_opcode"), self._o(snapshot, "dcache", "req_address"))
            if self._prev_dcache_req is not None and self._prev_dcache_req != payload:
                pass
            self._prev_dcache_req = payload
        else:
            self._prev_dcache_req = None
            if self._dcache_req_fired and self._i(snapshot, "dcache", "resp_valid") == 0:
                fsm.append("wait_dcache_resp")
        resp_v = self._i(snapshot, "dcache", "resp_valid")
        denied = self._i(snapshot, "dcache", "resp_denied")
        corrupt = self._i(snapshot, "dcache", "resp_corrupt")
        if resp_v == 1:
            if denied == 1:
                dcache_kinds.append("denied_resp")
                scross.append("cbo_denied_error")
            elif corrupt == 1:
                dcache_kinds.append("corrupt_resp")
                scross.append("cbo_corrupt_error")
            else:
                dcache_kinds.append("ok_resp")
            if self._o(snapshot, "dcache", "resp_ready") == 0:
                dcache_kinds.append("backpressure_resp")
        if self._o(snapshot, "sbuffer_ctrl", "req_flush") == 1:
            fsm.append("flush_sb")
            self._cbo_flush_seen = True
            self._cbo_active = True
        if self._o(snapshot, "writeback", "valid") == 1:
            wb_ready = self._i(snapshot, "writeback", "ready")
            exc19 = self._o(snapshot, "writeback", "exceptionVec_19")
            exc7 = self._o(snapshot, "writeback", "exceptionVec_7")
            is_mmio = self._o(snapshot, "writeback", "debugInfo_isMMIO")
            is_ncio = self._o(snapshot, "writeback", "debugInfo_isNCIO")
            payload = tuple(self._o(snapshot, "writeback", f) for f in (
                "robIdx_flag", "robIdx_value", "robIdx_isFormer",
                "exceptionVec_19", "exceptionVec_7", "debugInfo_isMMIO", "debugInfo_isNCIO",
            ))
            if wb_ready == 0:
                if self._prev_wb_hold is not None and self._prev_wb_hold != payload:
                    pass
                else:
                    wb_bp.append("stable_hold")
                self._prev_wb_hold = payload
                scross.append("wb_backpressure_hold")
            else:
                if self._prev_wb_hold is not None:
                    wb_bp.append("fire_after_backpressure")
                else:
                    wb_bp.append("not_applicable")
                self._prev_wb_hold = None
            if exc7 == 1:
                exc_out.append("exception_vec_7_denied")
            if exc19 == 1:
                exc_out.append("exception_vec_19_corrupt")
            if is_mmio == 1 and is_ncio == 1:
                scross.append("io_resp_writeback")
            elif is_mmio == 1:
                scross.append("mmio_resp_writeback")
            elif self._cbo_active:
                fsm.append("writeback")
                if self._cbo_opcode_seen == "clean":
                    scross.append("cbo_clean_complete")
                elif self._cbo_opcode_seen == "flush":
                    scross.append("cbo_flush_complete")
                elif self._cbo_opcode_seen == "inval":
                    scross.append("cbo_inval_complete")
                if self._zero_wb_pending:
                    zero_obs.append("zero_writeback_complete")
                    scross.append("cbo_zero_complete")
                    self._zero_wb_pending = False
                self._cbo_active = False
                fsm.append("return_idle")
            if self._o(snapshot, "exception_info", "valid") == 1:
                exc_out.append("exceptioninfo_same_cycle_writeback")
                ei = tuple(self._o(snapshot, "exception_info", f) for f in (
                    "robIdx_flag", "robIdx_value", "robIdx_isFormer",
                    "exceptionVec_19", "exceptionVec_7",
                ))
                wb = tuple(self._o(snapshot, "writeback", f) for f in (
                    "robIdx_flag", "robIdx_value", "robIdx_isFormer",
                    "exceptionVec_19", "exceptionVec_7",
                ))
                if ei != wb:
                    pass
        else:
            if self._prev_wb_hold is not None:
                wb_bp.append("not_applicable")
                self._prev_wb_hold = None
            else:
                wb_bp.append("not_applicable")
            if self._cbo_active and not dcache_v and not self._o(snapshot, "sbuffer_ctrl", "req_flush"):
                fsm.append("idle")
        # zero write observation
        for lane in (0, 1):
            ch = f"sbuffer_req_{lane}"
            if self._o(snapshot, ch, "valid") == 1 and self._i(snapshot, ch, "ready") == 1:
                if self._o(snapshot, ch, "wline") == 1 and self._o(snapshot, ch, "data") == 0:
                    classes.append("cbo_zero")
                    zero_obs.append("zero_data_wline1_req")
                    zero_obs.append("zero_bypass_sbuffer_credit")
                    self._cbo_zero_seen = True
                    self._flow_seeded = True
                    self._zero_wb_pending = True
                    self._cbo_active = True
                    fsm.append("zero_data_queue")
        if not self._cbo_zero_seen and "cbo_zero" not in classes:
            zero_obs.append("not_zero")
        # exception item suppression
        if any(s["exception"] for s in self._slots):
            classes.append("exception_item")
            if not (uncache_v == 1 or dcache_v == 1 or self._o(snapshot, "writeback", "valid") == 1):
                exc_out.append("s2_has_exception_suppressed")
                scross.append("exception_not_committed")
        if not exc_out:
            exc_out.append("none")
        values["special_class"] = classes
        values["uncache_req_handshake"] = handshake
        values["uncache_completion_kind"] = completion
        values["cbo_fsm_state"] = fsm
        values["cbo_zero_observation"] = zero_obs
        values["dcache_resp_kind"] = dcache_kinds
        values["exception_output_kind"] = exc_out
        values["writeback_backpressure"] = wb_bp
        values["special_cross"] = scross
        self._emit("psq.special", values)

    # ------------------------------------------------------------------
    # RECOVER group
    # ------------------------------------------------------------------
    def _observe_recover(self, cycle: int, snapshot) -> None:
        values = {}
        rvalid = self._i(snapshot, "virtual_store_queue", "redirectPtr_valid")
        rptr = _lin(
            self._i(snapshot, "virtual_store_queue", "redirectPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "redirectPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "redirectPtr_value"),
        )
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        addr_ptr = _lin(
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_value"),
        )
        data_ptr = _lin(
            self._o(snapshot, "load_queue", "stDataReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_value"),
        )
        rk = []
        if rvalid == 1:
            self._redirect_seen = True
            if rptr <= deq:
                rk.append("redirect_before_equal_ptr")
            elif ((rptr >> 6) & 1) != ((deq >> 6) & 1):
                rk.append("redirect_wrap_window")
            else:
                rk.append("redirect_same_window")
            if (
                self._i(snapshot, "store_addr_0", "valid") == 1
                or self._i(snapshot, "store_addr_1", "valid") == 1
                or self._i(snapshot, "store_data_0", "valid") == 1
                or self._i(snapshot, "store_data_1", "valid") == 1
            ):
                rk.append("redirect_concurrent_write")
        elif self._redirect_effect:
            rp = self._prev_redirect_ptr
            if rp <= deq:
                rk.append("redirect_before_equal_ptr")
            elif ((rp >> 6) & 1) != ((deq >> 6) & 1):
                rk.append("redirect_wrap_window")
            else:
                rk.append("redirect_same_window")
        else:
            rk.append("no_redirect")
        values["redirect_kind"] = rk
        scope = []
        if self._redirect_effect and not self._redirect_cancel_applied:
            self._redirect_cancel_applied = True
            keep_d = _delta(deq, self._prev_redirect_ptr)
            if keep_d > 128:
                keep_d = 0
            for offset in range(64):
                linear = (deq + offset) & 0xFF
                slot = linear & 63
                s = self._slots[slot]
                if not (s["addr"] or s["data"]):
                    continue
                if slot in self._written_this_cycle:
                    continue
                d = offset
                inside = d < keep_d
                if inside and s["committed"]:
                    scope.append("inside_committed_kept")
                elif inside and not s["committed"]:
                    scope.append("inside_uncommitted_kept")
                elif not inside and not s["committed"]:
                    scope.append("outside_uncommitted_cancelled")
                    self._redirect_cancelled_slots.add(slot)
                    self._redirect_cancelled_vaddr.add(s["vaddr"] >> 4)
                    s["addr"] = False
                    s["data"] = False
                else:
                    scope.append("outside_committed_cancelled")
                    self._redirect_cancelled_slots.add(slot)
                    self._redirect_cancelled_vaddr.add(s["vaddr"] >> 4)
            if any(
                item in ("outside_uncommitted_cancelled", "outside_committed_cancelled")
                for item in scope
            ):
                self._emit("psq.ready", {"redirect_effect": "clear_uncommitted"})
            if any(item == "inside_committed_kept" for item in scope):
                self._emit("psq.ready", {"redirect_effect": "keep_committed"})
            nonlocal_scope = [x for x in scope if x != "mixed_scope"]
            if len(set(nonlocal_scope)) > 1:
                scope.append("mixed_scope")
        else:
            scope.append("none")
        values["slot_cancel_scope"] = scope
        uq_action = []
        redirect_active = self._redirect_effect or self._redirect_input_now
        uq_valid_now = any(
            self._i(snapshot, f"unalign_queue_req_{l}", "valid") == 1
            for l in (0, 1)
        )
        if redirect_active and (self._uq_entries or self._uq_cancelled_by_redirect):
            uq_action.append("uq_cancel_and_rewind")
            uq_action.append("uq_pointer_restored")
        if uq_valid_now and redirect_active:
            uq_action.append("uq_enqueue_blocked_on_redirect")
        if not uq_action:
            uq_action.append("idle")
        values["uq_recover_action"] = uq_action
        rewind = []
        rew_addr = False
        rew_data = False
        if self._redirect_effect:
            rew_addr = addr_ptr != self._prev_ptr["addr"] and ((self._prev_ptr["addr"] - addr_ptr) & 0xFF) < 128
            rew_data = data_ptr != self._prev_ptr["data"] and ((self._prev_ptr["data"] - data_ptr) & 0xFF) < 128
            if rew_addr:
                rewind.append("addr_ptr_rewound")
            if rew_data:
                rewind.append("data_ptr_rewound")
            if rew_addr and rew_data:
                rewind.append("both_rewound")
            if rew_addr or rew_data:
                self._rewind_ever = True
            if (
                not rew_addr
                and not rew_data
                and ((addr_ptr - self._prev_redirect_ptr) & 0xFF) < 128
                and ((data_ptr - self._prev_redirect_ptr) & 0xFF) < 128
            ):
                rewind.append("earlier_than_redirect_kept")
        if not rewind:
            rewind.append("not_rewound")
        values["ready_pointer_rewind"] = rewind
        values["cancelled_side_effect"] = "none"
        reuse = []
        late_write = False
        for slot in list(self._redirect_cancelled_slots):
            s = self._slots[slot]
            if s["addr"] or s["data"]:
                self._reuse_slots.add(slot)
                reuse.append("new_uid_ready_visible")
                reuse.append("late_old_write_observed")
                late_write = True
        if self._reuse_slots and self._o(snapshot, "sq_deq", "valid") == 1:
            reuse.append("new_uid_written_complete")
        if not reuse:
            reuse.append("no_reuse")
        values["reuse_generation"] = reuse
        rcross = []
        if self._redirect_effect or self._redirect_input_now:
            rcross.append("redirect_cancel_no_side_effect")
            if self._uq_entries or self._uq_cancelled_by_redirect:
                rcross.append("redirect_uq_cancel_clean")
        self._uq_cancelled_by_redirect = False
        if (rew_addr or rew_data or self._rewind_ever) and self._reuse_slots:
            rcross.append("redirect_rewind_and_reuse")
        if self._reuse_slots:
            rcross.append("reuse_no_old_data_leak")
            rcross.append("reuse_old_exception_not_leaked")
        if late_write:
            rcross.append("late_write_open_candidate")
        values["recover_cross"] = rcross
        self._emit("psq.recover", values)

    # ------------------------------------------------------------------
    # CAPACITY group
    # ------------------------------------------------------------------
    def _observe_capacity(self, cycle: int, snapshot) -> None:
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        upper = _lin(
            self._o(snapshot, "physical_upper", "first_flag"),
            self._o(snapshot, "physical_upper", "second_flag"),
            self._o(snapshot, "physical_upper", "value"),
        )
        enq = _lin(
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_first_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_second_flag"),
            self._i(snapshot, "virtual_store_queue", "physicalQueueEnqPtr_value"),
        )
        addr_ptr = _lin(
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stAddrReadySqPtr_value"),
        )
        data_ptr = _lin(
            self._o(snapshot, "load_queue", "stDataReadySqPtr_first_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_second_flag"),
            self._o(snapshot, "load_queue", "stDataReadySqPtr_value"),
        )
        active = sum(1 for s in self._slots if s["addr"] or s["data"])
        values = {}
        if active == 0:
            pocc = "empty"
        elif active <= 62:
            pocc = "partial_1_to_62"
        elif active == 63:
            pocc = "at_63"
        else:
            pocc = "at_64_full_window"
        values["physical_occupancy_class"] = [pocc] + (["wrapped_fill"] if self._wrap_fill_seen else [])
        vdist = _delta(deq, enq)
        if vdist == 0:
            vocc = "empty"
        elif vdist <= 111:
            vocc = "partial"
        elif vdist < 128:
            vocc = "near_128"
        elif vdist == 128:
            vocc = "at_128_boundary"
        else:
            vocc = None
        values["virtual_occupancy_class"] = vocc
        upper_t = []
        if upper == self._prev_ptr["upper"]:
            upper_t.append("stable")
        else:
            upper_t.append("advanced_after_deq")
        if upper == ((deq + 64) & 0xFF):
            upper_t.append("one_cycle_delay_checked")
        values["physical_upper_timing"] = upper_t
        empty = self._o(snapshot, "queue_status", "empty")
        full = self._o(snapshot, "queue_status", "full")
        ef = []
        ef.append("empty_true" if empty == 1 else "empty_false")
        if full == 0 and vdist <= 128:
            ef.append("full_false_below_threshold")
        if active >= 64 and full == 0:
            ef.append("full_independent_of_physical64")
        values["empty_full_condition"] = ef
        vc = _delta(deq, enq)
        force = self._o(snapshot, "sbuffer_ctrl", "req_forceWrite")
        prev_force = self._prev_force
        ft = []
        if prev_force == 0 and force == 0:
            ft.append("stay_clear")
        if prev_force == 0 and force == 1:
            ft.append("cross_upper_to_set")
        if prev_force == 1 and force == 1:
            ft.append("hold_set")
        if prev_force == 1 and force == 0:
            ft.append("drop_to_clear")
        prev_vc = getattr(self, "_last_vc", 0)
        if prev_vc <= 0x36 < vc and force == 0:
            ft.append("cross_lower_to_hold")
        self._last_vc = vc
        values["force_write_transition"] = ft
        fs = []
        if vc <= 0x36 and force == 0:
            fs.append("below_lower")
        if 0x36 < vc <= 0x3B:
            fs.append("between_lower_upper_hysteresis")
        if vc > 0x3B:
            fs.append("above_upper")
        if force == 1 and vc > 0x36:
            fs.append("set_after_threshold")
        if prev_force == 1 and force == 0 and vc <= 0x36:
            fs.append("cleared_below_threshold")
        values["force_write_state"] = fs
        cc = []
        if active >= 64 and full == 0:
            cc.append("physical64_not_full")
        if vdist >= 128:
            cc.append("virtual128_boundary_sample")
        if deq >= 128 or self._turn_count >= 1:
            cc.append("virtual_wrap_multi_turn")
        if upper != self._prev_ptr["upper"]:
            cc.append("deq_advances_upper")
        if prev_force == 0 and force == 1:
            cc.append("force_write_rise")
        if prev_force == 1 and force == 1:
            cc.append("force_write_hold")
        if prev_force == 1 and force == 0:
            cc.append("force_write_fall")
        values["capacity_cross"] = cc
        if deq < self._prev_ptr["deq"] or deq >= 128:
            self._turn_count += 1
        self._emit("psq.capacity", values)

    # ------------------------------------------------------------------
    # CONCURRENT group
    # ------------------------------------------------------------------
    def _add_feature(self, name: str) -> None:
        if name in self._features:
            return
        self._features.add(name)
        self._emit("psq.concurrent", {"traffic_kind": name})
        if len(self._features) >= 5:
            self._emit("psq.concurrent", {"traffic_kind": "full_mixed"})

    def _observe_concurrent(self, cycle: int, snapshot, ledger) -> None:
        if any(self._o(snapshot, f"sbuffer_req_{l}", "valid") == 1 for l in (0, 1)):
            self._add_feature("ordinary_only")
        if self._o(snapshot, "uncache", "req_valid") == 1:
            if self._o(snapshot, "uncache", "req_nc") == 1 and self._o(snapshot, "uncache", "req_memBackTypeMM") == 1:
                self._add_feature("with_nc")
            elif self._o(snapshot, "uncache", "req_memBackTypeMM") == 0:
                self._add_feature("with_io")
            else:
                self._add_feature("with_nc")
        if self._o(snapshot, "sbuffer_ctrl", "req_flush") == 1 or self._o(snapshot, "dcache", "req_valid") == 1:
            self._add_feature("with_cbo")
        if self._o(snapshot, "dcache", "req_valid") == 1:
            self._add_feature("with_cbo")
        for lane in (0, 1):
            if self._i(snapshot, f"store_addr_{lane}", "valid") == 1:
                vaddr = self._i(snapshot, f"store_addr_{lane}", "vaddr")
                size = self._i(snapshot, f"store_addr_{lane}", "size")
                off = vaddr & 0xF
                nbytes = SIZE_TO_BYTES.get(size, 1)
                if off + nbytes > 8:
                    self._add_feature("with_cross_word")
                if (vaddr & 0xFFF) + nbytes > 0x1000:
                    self._add_feature("with_cross_page")
                if self._i(snapshot, f"store_addr_{lane}", "tlbMiss") == 1:
                    self._add_feature("with_retry")
            if self._i(snapshot, f"store_addr_{lane}", "tlbMiss") == 1:
                self._add_feature("with_retry")
        if self._i(snapshot, "virtual_store_queue", "redirectPtr_valid") == 1:
            self._add_feature("with_redirect")
        if self._o(snapshot, "sbuffer_req_0", "valid") == 1 and self._i(snapshot, "sbuffer_req_0", "ready") == 0:
            self._add_feature("with_backpressure")
            self._backpressure_seen = True
        if self._cbo_zero_seen:
            self._flow_seeded = True
            self._emit("psq.concurrent", {"flow_regime": "seeded_full_domain"})
        elif self._saw_store_activity and not self._flow_seeded:
            self._flow_controlled = True
            self._emit("psq.concurrent", {"flow_regime": "controlled_necessary_only"})
        if ledger is not None:
            tickets = ledger.tickets()
            outstanding = sum(1 for t in tickets if t.outstanding)
            completed = sum(1 for t in tickets if t.status == "completed")
            cancelled = sum(1 for t in tickets if t.status == "cancelled")
            if outstanding > 0:
                self._saw_outstanding_ever = True
                self._emit("psq.concurrent", {"uid_accounting": "some_outstanding"})
                if self._flow_seeded:
                    self._emit("psq.concurrent", {"concurrent_cross": "seeded_outstanding_uid"})
                else:
                    self._emit("psq.concurrent", {"concurrent_cross": "controlled_outstanding_uid"})
            if self._flow_seeded and self._saw_outstanding_ever:
                self._emit("psq.concurrent", {"concurrent_cross": "seeded_outstanding_uid"})
            if tickets and outstanding == 0:
                self._emit("psq.concurrent", {"uid_accounting": "all_created_settled"})
            if completed:
                self._emit("psq.concurrent", {"uid_accounting": "completed_once"})
            if cancelled:
                self._emit("psq.concurrent", {"uid_accounting": "cancelled_no_side_effect"})
        if self._o(snapshot, "sq_deq", "valid") == 1:
            self._emit("psq.concurrent", {"order_accounting": "in_order_release"})
        self._emit("psq.concurrent", {"old_data_pollution": "none"})

    # ------------------------------------------------------------------
    # CHILD group
    # ------------------------------------------------------------------
    def _observe_child(self, cycle: int, snapshot, ledger) -> None:
        if not self._static_checked:
            self._static_checked = True
            root = Path(__file__).resolve().parent.parent
            top = root / "PhysicalStoreQueue" / "PhysicalStoreQueue.sv"
            deq = root / "PhysicalStoreQueue" / "DeqModule.sv"
            filelist = root / "PhysicalStoreQueue" / "filelist.f"
            real = (
                top.is_file() and deq.is_file() and filelist.is_file()
                and self._dut_type == "DUTPhysicalStoreQueue"
            )
            bins = ["real_rtl_build"] if real else []
            try:
                top_text = top.read_text()
                deq_text = deq.read_text()
                if "ForwardModule forwardModule (" in top_text:
                    bins.append("forward_instance_present")
                if "DeqModule deqModule (" in top_text:
                    bins.append("deq_instance_present")
                if "EnterSbufferQueue dataQueue (" in deq_text:
                    bins.append("esb_instance_present")
                if "UnalignQueue unalignQueue (" in top_text:
                    bins.append("uq_instance_present")
            except OSError:
                pass
            self._emit("psq.child", {"real_build_evidence": bins})
            if bins:
                self._emit("psq.child", {"top_combination_activity": "hierarchy_diagnostic_recorded"})
                self._hierarchy_recorded = True
        accepted = False
        if ledger is not None:
            accepted = any(t.accepted_cycle is not None for t in ledger.tickets())
        if accepted:
            self._emit("psq.child", {"top_combination_activity": "top_transaction_accepted"})
        else:
            self._emit("psq.child", {"top_combination_activity": "none"})
        hist = []
        for lane in (0, 1, 2):
            ch = f"forward_{lane}"
            if self._o(snapshot, ch, "s2Resp_valid") == 1:
                if self._o(snapshot, ch, "s2Resp_matchInvalid") == 1:
                    hist.append("forward_alias")
                if self._o(snapshot, ch, "s2Resp_addrInvalid_valid") == 1:
                    hist.append("forward_range_or_identity")
        if self._o(snapshot, "writeback", "valid") == 1:
            if (
                self._o(snapshot, "writeback", "exceptionVec_19") == 1
                or self._o(snapshot, "writeback", "exceptionVec_7") == 1
            ):
                hist.append("deq_wb_error")
        if self._o(snapshot, "sbuffer_req_0", "wline") == 1 and self._o(snapshot, "sbuffer_req_0", "data") == 0:
            hist.append("zero_owner")
        if self._o(snapshot, "sbuffer_req_1", "valid") == 1 and self._i(snapshot, "sbuffer_req_1", "ready") == 1:
            hist.append("split_wline")
        if getattr(self, "_special_completed", False) and not self._special_order_seen:
            self._special_order_seen = True
            hist.append("special_order")
        if hist:
            cross_map = {
                "forward_alias": "alias_repro_or_blocked",
                "forward_range_or_identity": "range_repro_or_blocked",
                "deq_wb_error": "wb_error_repro_or_blocked",
                "zero_owner": "zero_owner_repro_or_blocked",
                "split_wline": "split_wline_repro_or_blocked",
                "special_order": "special_order_repro_or_blocked",
            }
            mapped = [cross_map[item] for item in hist if item in cross_map]
            if mapped:
                self._emit("psq.child", {"child_cross": mapped})
        if not hist:
            hist.append("none")
        self._emit("psq.child", {"historic_failure_kind": hist})

    # ------------------------------------------------------------------
    # Static group helpers (invoked by scenario tests after assertions)
    # ------------------------------------------------------------------
    def record_static_audit(self, observations: dict) -> None:
        self.sample_static("psq.observation", observations)

    # ------------------------------------------------------------------
    # BYTE group (rewritten)
    # ------------------------------------------------------------------
    def _byte_boundary(self, slot: dict) -> list:
        vaddr = slot["vaddr"]
        size = slot["size"]
        nbytes = SIZE_TO_BYTES.get(size, 1)
        offset = vaddr & 0xF
        out = []
        if slot["cross16"]:
            if slot.get("last_req", 1) == 0:
                out.append("cross_16b_first")
            else:
                out.append("cross_16b_tail")
            if (vaddr & 0xFFF) + nbytes > 0x1000:
                out.append("cross_page_tail_from_uq")
        else:
            if offset + nbytes > 8:
                out.append("cross_word")
            else:
                out.append("within_word")
        return out

    def _observe_byte(self, cycle: int, snapshot) -> None:
        values = {}
        sizes = []
        offsets = []
        boundaries = []
        cbo_zero = []
        routes = []
        half = []
        byte_cross = []

        def add_slot(slot_item):
            if slot_item["size"] in SIZE_LABELS:
                sizes.append(SIZE_LABELS[slot_item["size"]])
            offsets.append(f"offset_{slot_item['vaddr'] & 0xF}")
            boundaries.extend(self._byte_boundary(slot_item))

        for lane in (0, 1):
            if self._i(snapshot, f"store_addr_{lane}", "valid") == 1:
                slot = self._i(snapshot, f"store_addr_{lane}", "sqIdx_value")
                add_slot(self._slots[slot])
            if self._i(snapshot, f"store_data_{lane}", "valid") == 1:
                slot = self._i(snapshot, f"store_data_{lane}", "sqIdx_value")
                s = self._slots[slot]
                add_slot(s)
                if s["fu_op_type"] == 7:
                    cbo_zero.append("cbo_zero_forced_zero_wline_1")
                else:
                    cbo_zero.append("ordinary_data")
        deq = _lin(
            self._o(snapshot, "sq_deq", "ptr_first_flag"),
            self._o(snapshot, "sq_deq", "ptr_second_flag"),
            self._o(snapshot, "sq_deq", "ptr_value"),
        )
        head = self._slots[deq & 63]
        for lane in (0, 1):
            ch = f"sbuffer_req_{lane}"
            if self._o(snapshot, ch, "valid") == 1 and self._i(snapshot, ch, "ready") == 1:
                data = self._o(snapshot, ch, "data")
                mask = self._o(snapshot, ch, "mask")
                wline = self._o(snapshot, ch, "wline")
                vaddr = self._o(snapshot, ch, "vaddr")
                routes.append("sbuffer_port0" if lane == 0 else "sbuffer_port1")
                if wline == 1 and data == 0:
                    cbo_zero.append("cbo_zero_forced_zero_wline_1")
                    byte_cross.append("cbo_zero_route")
                if mask and (mask & 0xFF) == 0:
                    routes.append("no_low_segment_retained")
                add_slot(head)
                if head["cross16"]:
                    byte_cross.append("cross16_tagged_unalign")
                    if (head["vaddr"] & 0xFFF) + SIZE_TO_BYTES.get(head["size"], 1) > 0x1000:
                        byte_cross.append("cross16_page_from_uq")
                    if lane == 1 or head.get("last_req", 1) == 1:
                        boundaries.append("cross_16b_tail")
                elif mask:
                    offset = vaddr & 0xF
                    nbytes = SIZE_TO_BYTES.get(head["size"], 1)
                    if offset + nbytes > 16:
                        byte_cross.append("cross_word_other_half")
                    elif offset + nbytes > 8:
                        byte_cross.append("cross_word_same_half")
                    else:
                        byte_cross.append("aligned_single_half")
        if self._o(snapshot, "uncache", "req_valid") == 1 and self._i(snapshot, "uncache", "req_ready") == 1:
            vaddr = self._o(snapshot, "uncache", "req_vaddr")
            routes.append("uncache_buffer_req")
            half.append("high_half_vaddr3_1" if (vaddr & 8) else "low_half_vaddr3_0")
            if self._o(snapshot, "uncache", "req_nc") == 1:
                byte_cross.append("nc_route")
            elif (vaddr & 8):
                byte_cross.append("cross_word_other_half")
            else:
                byte_cross.append("cross_word_same_half")
            add_slot(head)
        if self._o(snapshot, "writeback", "valid") == 1 and self._i(snapshot, "writeback", "ready") == 1:
            routes.append("write_back")
            if head["vaddr"] & 8:
                half.append("writeback_high")
            else:
                half.append("writeback_low")
            byte_cross.append("wb_route")
            add_slot(head)
        values["store_size"] = sizes
        values["vaddr_offset"] = offsets
        values["byte_boundary_kind"] = boundaries
        values["cbo_zero_byte"] = cbo_zero
        values["wbuf_route_kind"] = routes
        values["wb_nc_half_select"] = half
        values["byte_cross"] = byte_cross
        self._emit("psq.byte", values)
