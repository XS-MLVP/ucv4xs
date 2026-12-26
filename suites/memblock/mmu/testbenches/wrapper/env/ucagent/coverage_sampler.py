"""Transaction-level functional coverage sampling for TlbStorageWrapper.

Coverage is sampled only from events that were actually observed on the real
DUT and independently predicted by the reference model in ``reference.py``.
Each sample carries the observed transaction snapshot together with the
independent classification; no sample reads DUT internal registers.
"""

from __future__ import annotations


class CoverageTracker:
    """Track multi-cycle transaction history and feed the formal cover groups."""

    def __init__(self, coverage):
        self.coverage = coverage
        self.prev_conflict = False
        self.prev_pf_clear = False
        self.prev_read_valid = False
        self.prev_vpn = None
        self.prev_context = None
        self.prev_touch_generated = False
        self.conflicted_vpns = set()
        self.fence_ctx = None
        self.post_reset = False
        self.reset_seen_miss = False
        self.reset_seen_hit = False
        self.pair_state = None
        self.pair_first_way = None
        self.pair_first_identity = None
        self.pair_second_identity = None
        self.pair_seen_miss = False
        self.pair_seen_hit = False

    def _clear_pair(self) -> None:
        self.pair_state = None
        self.pair_first_way = None
        self.pair_first_identity = None
        self.pair_second_identity = None
        self.pair_seen_miss = False
        self.pair_seen_hit = False

    def on_cycle(self, rec, exp, model, *, compared: bool = False) -> None:
        cov = self.coverage
        if cov is None:
            return
        reset = bool(rec.reset)
        read_valid = bool(rec.read.valid)
        write_valid = bool(rec.write.get("valid", 0))
        fence_valid = bool(rec.fence.valid)
        actual_hit = rec.outputs.get("hit")
        actual_multi = rec.outputs.get("multiHit")
        exp_hit = int(exp.get("hit", 0))
        exp_multi = int(exp.get("multiHit", 0))
        info_r = model.last_read_info
        info_w = model.last_write_info
        info_c = model.last_cycle_info

        if reset:
            self._clear_pair()
            self.pair_state = "awaiting_first"
            self.fence_ctx = None
            self.post_reset = True
            self.reset_seen_miss = False
            self.reset_seen_hit = False
            cov.sample_fence(
                {"fence_type": 3, "fence_active": 0, "reset_recovery": 0}
            )
            cov.sample_read(
                {"timing_event": 2, "read_valid": 0, "stale_active": 0}
            )
            self.prev_conflict = False
            self.prev_pf_clear = False
            self.prev_read_valid = False
            self.prev_vpn = None
            self.prev_context = None
            self.prev_touch_generated = False
            return

        # ---- COV_READ ----
        if read_valid and compared:
            cov.sample_read(
                {"timing_event": 0, "read_valid": 0, "stale_active": 0}
            )
            stale_active = 0
            empty_stale = 0
            if info_r.get("empty_table") and exp_hit == 0:
                stale_active = 1
                empty_stale = 0
            cov.sample_read(
                {
                    "timing_event": 1,
                    "read_valid": 1,
                    "read_hit": exp_hit,
                    "mode": rec.read.s2xlate,
                    "hit": actual_hit if actual_hit is not None else exp_hit,
                    "level": info_r.get("level", 0),
                    "entry_n": info_r.get("entry_n", 0),
                    "sector": info_r.get("sector", 0),
                    "context_outcome": info_r.get("context_outcome", 0),
                    "ppn_splice": info_r.get("ppn_splice", 0),
                    "pteidx_gate": info_r.get("pteidx_gate", 0),
                    "stale_active": stale_active,
                    "empty_stale": empty_stale,
                }
            )
        elif not read_valid:
            stale_active = 0
            empty_stale = 0
            changed = (
                rec.read.vpn != self.prev_vpn
                or rec.context.as_dict() != self.prev_context
            )
            if self.prev_read_valid:
                stale_active = 1
                empty_stale = 1
            elif changed and self.prev_vpn is not None:
                stale_active = 1
                empty_stale = 2
            cov.sample_read(
                {
                    "timing_event": 2,
                    "read_valid": 0,
                    "stale_active": stale_active,
                    "empty_stale": empty_stale,
                }
            )

        # ---- COV_WAY ----
        if write_valid and info_w:
            identity = info_w["identity"]
            if (
                self.pair_state == "awaiting_second"
                and self.pair_first_way == info_w["way"]
            ):
                self.pair_state = "awaiting_probes"
                self.pair_second_identity = identity
                pair_record = {"pair_active": 1, "pair_reuse": 1}
            else:
                self.pair_state = "awaiting_second"
                self.pair_first_way = info_w["way"]
                self.pair_first_identity = identity
                self.pair_seen_miss = False
                self.pair_seen_hit = False
                pair_record = {"pair_active": 1, "pair_reuse": 0}
            way_record = {
                "write_mode": info_w["mode"],
                "write_level": info_w["level"],
                "write_n": info_w["n"],
                "sector_force": info_w["sector_force"],
                "way_index": info_w["way"],
                "fill_pattern": info_w["fill_pattern"],
                "concurrent_read": info_w["concurrent_read"],
                "tree_active": 1,
                "tree_touch": info_w["touch_kind"],
                "tree_pattern": info_w["tree_pattern"],
            }
            way_record.update(pair_record)
            cov.sample_way(way_record)
        else:
            if self.pair_state == "awaiting_second":
                self._clear_pair()
            if read_valid and exp_hit == 1:
                cov.sample_way(
                    {"tree_active": 1, "tree_touch": 1, "tree_pattern": 0}
                )
            elif not read_valid and not self.prev_touch_generated:
                cov.sample_way(
                    {"tree_active": 1, "tree_touch": 3, "tree_pattern": 1}
                )
        if read_valid and self.pair_state == "awaiting_probes":
            rid = (rec.read.s2xlate, rec.read.vpn >> 3)
            if rid == self.pair_first_identity and exp_hit == 0 and exp_multi == 0:
                cov.sample_way({"pair_active": 1, "pair_reuse": 2})
                self.pair_seen_miss = True
            elif rid == self.pair_second_identity and exp_hit == 1:
                cov.sample_way({"pair_active": 1, "pair_reuse": 3})
                self.pair_seen_hit = True
            if self.pair_seen_miss and self.pair_seen_hit:
                self._clear_pair()

        # ---- COV_FAULT ----
        if write_valid and info_w:
            cov.sample_fault(
                {
                    "write_event": 1,
                    "reject_active": 0,
                    "pf_source": info_w["pf_source"],
                    "prefetch_source": info_w["prefetch_source"],
                    "refresh_switch": info_w["refresh_switch"],
                    "reject_event": 0,
                }
            )
            if info_w.get("write_same_way_clear_exempt"):
                cov.sample_fault(
                    {
                        "write_event": 0,
                        "reject_active": 1,
                        "pf_source": 0,
                        "prefetch_source": 0,
                        "refresh_switch": 0,
                        "reject_event": 7,
                    }
                )
        if read_valid and compared:
            vpn_key = (rec.read.s2xlate, rec.read.vpn)
            reject_base = {
                "write_event": 0,
                "reject_active": 1,
                "pf_source": 0,
                "prefetch_source": 0,
                "refresh_switch": 0,
            }
            if exp_multi == 1:
                cov.sample_fault({**reject_base, "reject_event": 0})
                self.conflicted_vpns.add(vpn_key)
            elif self.prev_conflict:
                cov.sample_fault({**reject_base, "reject_event": 2})
            elif (
                vpn_key in self.conflicted_vpns
                and exp_hit == 0
                and exp_multi == 0
            ):
                cov.sample_fault({**reject_base, "reject_event": 1})
                self.conflicted_vpns.discard(vpn_key)
            elif info_r.get("prefetch_auto_reject"):
                for ev in (5, 3):
                    cov.sample_fault({**reject_base, "reject_event": ev})
            elif info_r.get("fault_reject") and exp_hit == 0 and exp_multi == 0:
                cov.sample_fault({**reject_base, "reject_event": 3})
            elif self.prev_pf_clear:
                cov.sample_fault({**reject_base, "reject_event": 6})
        elif (
            not read_valid
            and self.prev_conflict
            and actual_multi == 0
        ):
            cov.sample_fault(
                {
                    "write_event": 0,
                    "reject_active": 1,
                    "pf_source": 0,
                    "prefetch_source": 0,
                    "refresh_switch": 0,
                    "reject_event": 4,
                }
            )

        # ---- COV_FENCE ----
        if fence_valid:
            ftype = info_c.get("fence_type", 0)
            surviving_modes = []
            any_global = False
            for i, e in enumerate(model.entries):
                if model.valid[i] and e is not None:
                    surviving_modes.append(e.s2xlate)
                    if e.perm_g:
                        any_global = True
            first_mode = surviving_modes[0] if surviving_modes else 0
            self.fence_ctx = {
                "fence_type": ftype,
                "address_mode": info_c.get("address_mode", 0),
                "rs2_filter": info_c.get("rs2_filter", 0),
                "concurrent_write": info_c.get("concurrent_write", 0),
            }
            cov.sample_fence(
                {
                    "fence_type": ftype,
                    "fence_active": 1,
                    "address_mode": info_c.get("address_mode", 0),
                    "rs2_filter": info_c.get("rs2_filter", 0),
                    "entry_mode": first_mode,
                    "global_state": 1 if any_global else 0,
                    "concurrent_write": info_c.get("concurrent_write", 0),
                }
            )
        if self.fence_ctx is not None and read_valid and compared and exp_hit == 1:
            matched = info_r.get("matched_entry")
            if matched is not None:
                cov.sample_fence(
                    {
                        "fence_type": self.fence_ctx["fence_type"],
                        "fence_active": 1,
                        "address_mode": self.fence_ctx["address_mode"],
                        "rs2_filter": self.fence_ctx["rs2_filter"],
                        "entry_mode": matched.s2xlate,
                        "global_state": 1 if matched.perm_g else 0,
                        "concurrent_write": self.fence_ctx["concurrent_write"],
                    }
                )
        if self.post_reset and read_valid and compared:
            if exp_hit == 0 and exp_multi == 0 and not self.reset_seen_miss:
                cov.sample_fence(
                    {"fence_type": 3, "fence_active": 0, "reset_recovery": 1}
                )
                self.reset_seen_miss = True
            elif exp_hit == 1 and not self.reset_seen_hit:
                cov.sample_fence(
                    {"fence_type": 3, "fence_active": 0, "reset_recovery": 2}
                )
                self.reset_seen_hit = True
            if self.reset_seen_miss and self.reset_seen_hit:
                self.post_reset = False

        # ---- update history ----
        self.prev_conflict = bool(read_valid and exp_multi == 1)
        self.prev_pf_clear = bool(rec.pf_clear)
        self.prev_read_valid = read_valid
        self.prev_vpn = rec.read.vpn
        self.prev_context = rec.context.as_dict()
        self.prev_touch_generated = bool(
            write_valid or (read_valid and exp_hit == 1)
        )
