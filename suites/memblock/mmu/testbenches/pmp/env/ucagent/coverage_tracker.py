"""Transaction-level functional coverage sampler for the PMP DUT.

The tracker consumes real accepted CSR writes, real rising-edge table
snapshots and asynchronous reset transitions from ``PMPEnv``.  Classification
uses an independent shadow table built from ``PMP/component_spec.md``
(P-WRITE, P-TABLE, P-RESET, Appendix B); it never reads DUT outputs to form an
expectation.  DUT observations are used only for the observed outcome buckets
(table changed/held, actual mask shape).
"""

ADDR_MASK = (1 << 46) - 1
ADDR_LOW45_MASK = (1 << 45) - 1
MASK48_ALL_ONES = (1 << 48) - 1
PMP_FIELDS = ("cfg_l", "cfg_a", "cfg_x", "cfg_w", "cfg_r", "addr", "mask")
PMA_FIELDS = (
    "cfg_c",
    "cfg_atomic",
    "cfg_a",
    "cfg_x",
    "cfg_w",
    "cfg_r",
    "addr",
    "mask",
)

PMA_CFG_RESET_WORDS = (0, 0, 0x0B0B0F0B00000000, 0x186F0B080B0B0F0B)
PMA_ADDR_RESET = [0] * 20 + [
    0x4000000,
    0x8000000,
    0xC004000,
    0xC014000,
    0xE008000,
    0xE008400,
    0xE400000,
    0xE400800,
    0xE800000,
    0x20000000,
    0x20000000000,
    0x1FFFFFFFFFFF,
]

PMP_CFG_CODES = (0x3A0, 0x3A2, 0x3A4, 0x3A6)
PMA_CFG_CODES = (0x7C0, 0x7C2, 0x7C4, 0x7C6)
PMP_CFG_ODD_HOLES = (0x3A1, 0x3A3, 0x3A5, 0x3A7)
PMA_CFG_ODD_HOLES = (0x7C1, 0x7C3, 0x7C5, 0x7C7)

PMA_DEFAULT_FIELD_GROUPS = (
    "pma_cfg_group0",
    "pma_cfg_group1",
    "pma_cfg_group2",
    "pma_cfg_group3",
    "pma_addr_0_19_zero",
    "pma_addr_20_31_init",
    "pma_mask_0_30_fff",
    "pma_mask_31_allones",
)


class PmpShadowModel:
    """Independent reference table used only to classify observed events."""

    def __init__(self):
        self.cfg = {"pmp": [0] * 32, "pma": [0] * 32}
        for group, word in enumerate(PMA_CFG_RESET_WORDS):
            for byte_pos in range(8):
                self.cfg["pma"][8 * group + byte_pos] = (
                    word >> (8 * byte_pos)
                ) & 0xFF
        self.addr = {"pmp": [0] * 32, "pma": list(PMA_ADDR_RESET)}
        self.mask = {
            "pmp": [0] * 32,
            "pma": [0xFFF] * 31 + [MASK48_ALL_ONES],
        }

    @staticmethod
    def decode(addr):
        if addr in PMP_CFG_CODES:
            return "pmp", "cfg", (addr - 0x3A0) // 2
        if 0x3B0 <= addr <= 0x3CF:
            return "pmp", "addr", addr - 0x3B0
        if addr in PMA_CFG_CODES:
            return "pma", "cfg", (addr - 0x7C0) // 2
        if 0x7C8 <= addr <= 0x7E7:
            return "pma", "addr", addr - 0x7C8
        return None

    @staticmethod
    def calc_mask(addr, mode):
        t = (((addr & ADDR_LOW45_MASK) << 1) | (mode & 1) | 0x3FF) & ADDR_MASK
        upper = t & (~((t + 1) & ADDR_MASK) & ADDR_MASK)
        return (upper << 2) | 0b11

    def apply_write(self, addr, data):
        target = self.decode(addr)
        if target is None:
            return None
        table, kind, index = target
        if kind == "cfg":
            group = index
            for byte_pos in range(8):
                item = 8 * group + byte_pos
                old = self.cfg[table][item]
                if (old >> 7) & 1:
                    continue
                raw = (data >> (8 * byte_pos)) & 0xFF
                mode_in = (raw >> 3) & 0b11
                mode = 0b11 if mode_in in (0b10, 0b11) else mode_in
                r = raw & 1
                w = ((raw >> 1) & 1) & r
                new = (
                    (raw & 0x80)
                    | (raw & 0x60)
                    | (mode << 3)
                    | (((raw >> 2) & 1) << 2)
                    | (w << 1)
                    | r
                )
                self.cfg[table][item] = new
                if mode & 0b10:
                    self.mask[table][item] = self.calc_mask(
                        self.addr[table][item], mode
                    )
            return target

        item = index
        old = self.cfg[table][item]
        locked = bool((old >> 7) & 1)
        if not locked and item < 31:
            nxt = self.cfg[table][item + 1]
            if ((nxt >> 7) & 1) and (((nxt >> 3) & 0b11) == 0b01):
                locked = True
        if not locked:
            new_addr = data & ADDR_MASK
            mode = (old >> 3) & 0b11
            self.addr[table][item] = new_addr
            self.mask[table][item] = self.calc_mask(new_addr, mode)
        return target


class PMPCoverageTracker:
    """Sample the seven formal PMP covergroups from real DUT transactions."""

    def __init__(self, groups):
        self.groups = groups
        self.model = PmpShadowModel()
        self.pending = None
        self.prev_state = None
        self.prev_valid = 0
        self.writes_seen = 0
        self.last_data_by_addr = {}
        self.lock_install_commit = {}
        self.commit_index = 0
        self.reset_assert = None
        self.awaiting_release_edge = False
        self.release_new_pending = None

    def _sample(self, group_name, payload):
        group = self.groups.get(group_name)
        if group is not None:
            group.sample(payload)

    def _sample_reset_default(self, context, state):
        if self.reset_assert is None:
            return
        if context in self.reset_assert["sampled_contexts"]:
            return
        self.reset_assert["sampled_contexts"].add(context)
        self._sample(
            "pmp.reset.default",
            {
                "table": "pmp",
                "reset_context": context,
                "default_field_group": "pmp_all_zero",
            },
        )
        for field_group in PMA_DEFAULT_FIELD_GROUPS:
            self._sample(
                "pmp.reset.default",
                {
                    "table": "pma",
                    "reset_context": context,
                    "default_field_group": field_group,
                },
            )

    def on_reset_asserted(self, state, *, wait_falling=False):
        history = "pending_write" if self.pending is not None else "no_pending"
        writes_before = self.writes_seen
        self.reset_assert = {
            "history": history,
            "writes_seen": writes_before,
            "wait_falling": wait_falling,
            "valid_during_reset": False,
            "sampled_contexts": set(),
        }
        self.pending = None
        self.model = PmpShadowModel()
        self.prev_state = state
        self.prev_valid = 0
        self.writes_seen = 0
        self.last_data_by_addr = {}
        self.lock_install_commit = {}
        self.awaiting_release_edge = False
        self.release_new_pending = None
        context = None
        if history == "pending_write":
            context = None
        elif wait_falling and writes_before > 0:
            context = "async_off_edge"
        elif writes_before == 0:
            context = "first_power_on"
        else:
            context = "after_write_deviation"
        if context is not None:
            self._sample_reset_default(context, state)

    def on_reset_released(self):
        self.awaiting_release_edge = True

    def on_rising_edge(self, bus, state, reset_level):
        valid = bus["valid"].as_int()
        addr = bus["addr"].as_int()
        data = bus["data"].as_int()
        if reset_level == 1:
            if valid == 1 and self.reset_assert is not None:
                self.reset_assert["valid_during_reset"] = True
                self._sample_reset_default("valid_during_reset", state)
            self.pending = None
            self.prev_state = state
            self.prev_valid = 0
            return

        if self.awaiting_release_edge:
            release_kind = "valid_new_write" if valid == 1 else "idle"
            history = (
                self.reset_assert["history"]
                if self.reset_assert is not None
                else "no_pending"
            )
            self._sample_release_cancel(history, release_kind)
            self.awaiting_release_edge = False
            if valid == 1:
                self.release_new_pending = {
                    "history": history,
                    "addr": addr,
                    "data": data,
                }
            else:
                self.release_new_pending = None

        same_target = (
            valid == 1
            and addr in self.last_data_by_addr
            and self.last_data_by_addr[addr] != data
        )
        prev_pending = self.pending
        self.pending = None
        commit_info = None
        if prev_pending is not None:
            commit_info = self._process_commit(prev_pending, state)

        if self.release_new_pending is not None and prev_pending is not None:
            if (
                prev_pending[0] == self.release_new_pending["addr"]
                and prev_pending[1] == self.release_new_pending["data"]
            ):
                if commit_info is not None and commit_info["updated"]:
                    self._sample(
                        "pmp.reset.cancel",
                        {
                            "history_at_assert": self.release_new_pending["history"],
                            "release_first_cycle": "valid_new_write",
                            "cancel_observation": "release_new_commit_once",
                        },
                    )
            self.release_new_pending = None

        self._sample_align(
            valid, addr, data, prev_pending, same_target
        )

        if valid == 1:
            self.pending = (addr, data)
            self.writes_seen += 1
            self.last_data_by_addr[addr] = data

        self.prev_state = state
        self.prev_valid = valid

    def _sample_release_cancel(self, history, release_kind):
        labels = []
        if history == "pending_write":
            labels.append("pending_canceled")
        if self.reset_assert is not None:
            if self.reset_assert["valid_during_reset"]:
                labels.append("valid_during_reset_no_select")
            if (
                history == "no_pending"
                and not self.reset_assert["valid_during_reset"]
                and self.reset_assert["writes_seen"] > 0
            ):
                labels.append("idle_reset_no_side_effect")
        if release_kind == "idle":
            labels.append("release_idle_no_change")
        for label in labels:
            self._sample(
                "pmp.reset.cancel",
                {
                    "history_at_assert": history,
                    "release_first_cycle": release_kind,
                    "cancel_observation": label,
                },
            )

    def _sample_align(self, valid, addr, data, prev_pending, same_target):
        if self.prev_valid == 0 and valid == 0:
            transition = "invalid_cycle"
        elif self.prev_valid == 0 and valid == 1:
            transition = "isolated_valid"
        elif self.prev_valid == 1 and valid == 1:
            transition = "continuous_valid"
        else:
            transition = "valid_then_invalid"

        labels = []
        if prev_pending is not None:
            labels.append("sampled_history_commit")
            if valid == 1 and (addr, data) != prev_pending:
                labels.append("current_bus_differs")
            if valid == 0:
                labels.append("invalid_isolates_prior_commit")
        if valid == 1:
            if same_target:
                labels.append("same_target_new_data")
            if not labels:
                labels.append("sampled_history_commit")
        if (
            valid == 0
            and prev_pending is None
            and self.writes_seen > 0
            and self.prev_valid == 0
        ):
            labels.append("idle_tail_no_residual")
        for label in labels:
            self._sample(
                "pmp.write.align",
                {
                    "valid_transition": transition,
                    "align_observation": label,
                },
            )

    @staticmethod
    def _classify_decode(addr):
        if addr in PMP_CFG_CODES:
            return "pmp_cfg"
        if 0x3B0 <= addr <= 0x3CF:
            return "pmp_addr"
        if addr in PMA_CFG_CODES:
            return "pma_cfg"
        if 0x7C8 <= addr <= 0x7E7:
            return "pma_addr"
        if addr in PMP_CFG_ODD_HOLES:
            return "pmp_cfg_odd_hole"
        if addr in PMA_CFG_ODD_HOLES:
            return "pma_cfg_odd_hole"
        return "outside"

    @staticmethod
    def _item_boundary(item):
        return {
            0: "item0",
            7: "cross_7_8",
            15: "cross_15_16",
            23: "cross_23_24",
            31: "item31",
        }.get(item, "other")

    @staticmethod
    def _mask_shape(state, table, item):
        mask = state.values[f"{table}_{item}_mask"]
        if mask == 0xFFF:
            return "low12_ones"
        if mask == MASK48_ALL_ONES:
            return "all_ones_48"
        return "general_pattern"

    def _isolation_choice(self, table, group, state):
        prev = self.prev_state.values if self.prev_state is not None else {}
        cur = state.values
        other = "pma" if table == "pmp" else "pmp"
        unselected_held = all(
            cur[name] == prev.get(name)
            for name in cur
            if name.startswith(other + "_")
        )
        fields = PMP_FIELDS if table == "pmp" else PMA_FIELDS
        outside_held = all(
            cur[f"{table}_{index}_{field}"] == prev.get(f"{table}_{index}_{field}")
            for index in range(32)
            if index // 8 != group
            for field in fields
        )
        if unselected_held and outside_held:
            return (
                "unselected_table_hold"
                if group % 2 == 0
                else "outside_group_hold"
            )
        if unselected_held:
            return "unselected_table_hold"
        if outside_held:
            return "outside_group_hold"
        return None

    def _process_commit(self, pending, state):
        addr, data = pending
        self.commit_index += 1
        target = PmpShadowModel.decode(addr)
        old_cfg = old_addr = old_mask = None
        if target is not None:
            table = target[0]
            old_cfg = list(self.model.cfg[table])
            old_addr = list(self.model.addr[table])
            old_mask = list(self.model.mask[table])
        self.model.apply_write(addr, data)

        old_state = self.prev_state.values if self.prev_state is not None else None
        updated = old_state is not None and dict(state.values) != dict(old_state)
        self._sample(
            "pmp.write.decode",
            {
                "csr_addr": addr,
                "decode_target": self._classify_decode(addr),
                "commit_outcome": "table_updated" if updated else "table_held",
            },
        )

        if target is not None:
            table, kind, index = target
            if kind == "cfg":
                self._sample_cfg_commit(
                    table, index, data, old_cfg, state
                )
            else:
                self._sample_addr_commit(
                    table, index, data, old_cfg, state
                )
        return {"target": target, "updated": updated}

    def _sample_cfg_commit(self, table, group, data, old_cfg, state):
        new_cfg = self.model.cfg[table]
        commit = self.commit_index
        n_old_locked = sum(
            1 for j in range(8) if (old_cfg[8 * group + j] >> 7) & 1
        )
        labels = []
        if n_old_locked == 0:
            labels.append("unlocked_write")
        if 0 < n_old_locked < 8:
            labels.append("partial_group_lock")
        if n_old_locked > 0 and any(
            ((old_cfg[8 * group + j] >> 7) & 1)
            and new_cfg[8 * group + j] == old_cfg[8 * group + j]
            for j in range(8)
        ):
            labels.append("locked_hold")
        self_hold = False
        post_hold = False
        for j in range(8):
            item = 8 * group + j
            old = old_cfg[item]
            if (old >> 7) & 1 and new_cfg[item] == old:
                installed = self.lock_install_commit.get((table, item))
                if installed is not None:
                    if installed == commit - 1:
                        self_hold = True
                    elif installed <= commit - 2:
                        post_hold = True
        if self_hold:
            labels.append("self_lock_hold")
        if post_hold:
            labels.append("post_lock_group_hold")
        for j in range(8):
            item = 8 * group + j
            if not ((old_cfg[item] >> 7) & 1) and ((new_cfg[item] >> 7) & 1):
                self.lock_install_commit[(table, item)] = commit

        isolation = self._isolation_choice(table, group, state)
        if isolation is not None:
            for j in range(8):
                raw = (data >> (8 * j)) & 0xFF
                mode_in = (raw >> 3) & 0b11
                wr = raw & 0b11
                for label in labels:
                    self._sample(
                        "pmp.table.cfg",
                        {
                            "table": table,
                            "byte_pos": j,
                            "input_mode": mode_in,
                            "wr_combo": wr,
                            "lock_history": label,
                            "table_isolation": isolation,
                        },
                    )

        for j in range(8):
            item = 8 * group + j
            if item < 31 and not ((old_cfg[item] >> 7) & 1):
                nxt = old_cfg[item + 1]
                if ((nxt >> 7) & 1) and (((nxt >> 3) & 0b11) == 0b01):
                    self._sample(
                        "pmp.table.addr",
                        {
                            "table": table,
                            "permission": "neighbor_cfg_allowed",
                            "item_boundary": self._item_boundary(item),
                        },
                    )

        for j in range(8):
            item = 8 * group + j
            old = old_cfg[item]
            new = new_cfg[item]
            new_mode = (new >> 3) & 0b11
            if (old >> 7) & 1:
                trigger = "locked_byte_hold"
                shape = "held_unchanged"
            elif new_mode & 0b10:
                trigger = "cfg_write_recalc_high_a"
                shape = self._mask_shape(state, table, item)
            else:
                trigger = "cfg_no_trigger_low_a"
                shape = "held_unchanged"
            self._sample(
                "pmp.table.mask",
                {"table": table, "trigger": trigger, "mask_shape": shape},
            )

    def _sample_addr_commit(self, table, item, data, old_cfg, state):
        old = old_cfg[item]
        own_locked = bool((old >> 7) & 1)
        next_locked = False
        next_a = None
        if item < 31:
            nxt = old_cfg[item + 1]
            next_locked = bool((nxt >> 7) & 1)
            next_a = (nxt >> 3) & 0b11
        allowed = not (
            own_locked or (next_locked and next_a == 0b01)
        )
        high18 = (data >> 46) != 0
        own_a = (old >> 3) & 0b11
        labels = []
        if allowed:
            labels.append("allowed")
            if high18:
                labels.append("high18_nonzero")
            if own_a == 0:
                labels.append("mode_a00_allowed")
            if next_locked and next_a != 0b01:
                labels.append("allow_next_lock_other")
        else:
            if own_locked:
                labels.append("reject_self_lock")
            elif next_locked and next_a == 0b01:
                labels.append("reject_next_lock_a01")
        if item == 31:
            labels.append("item31_self_only")
        boundary = self._item_boundary(item)
        for label in labels:
            self._sample(
                "pmp.table.addr",
                {
                    "table": table,
                    "permission": label,
                    "item_boundary": boundary,
                },
            )

        if allowed:
            trigger = "addr_write_recalc"
            shape = self._mask_shape(state, table, item)
        else:
            trigger = "rejected_addr_hold"
            shape = "held_unchanged"
        self._sample(
            "pmp.table.mask",
            {"table": table, "trigger": trigger, "mask_shape": shape},
        )

        if not allowed and own_locked:
            self._sample(
                "pmp.table.cfg",
                {
                    "table": table,
                    "byte_pos": item % 8,
                    "input_mode": (old >> 3) & 0b11,
                    "wr_combo": old & 0b11,
                    "lock_history": "post_lock_addr_reject",
                    "table_isolation": "outside_group_hold",
                },
            )
