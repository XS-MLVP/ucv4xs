"""Independent functional-coverage tracker for TLB_3.

Samples the three formal groups COV-DATA, COV-WALK and COV-TABLE from real
DUT transactions observed on the top-level ports.  Classification uses an
independent configuration/table/GPA history model built only from the driven
inputs and the sampled output snapshot; it never reads DUT internal state and
never feeds coverage values back into the comparison path.
"""

from __future__ import annotations

from typing import Any, Dict, List, Mapping, Optional, Tuple

from suites.memblock.mmu.testbenches.dtlb_prefetch.env.ucagent.transactions import (
    Config,
    Fence,
    Fill,
    LANES,
    Pending,
    Query,
    Redirect,
)

VPN_MASK = (1 << 38) - 1
S1_TAG_MASK = (1 << 35) - 1
S2_TAG_MASK = (1 << 38) - 1
S1_VALIDIDX_MASK = 0xFF

DMODE_NAMES = {0: "user", 1: "supervisor", 3: "machine"}
STAGE_NAMES = {0: "s0", 1: "s1", 2: "s2", 3: "joint"}


def _cfg_changed(cfg: Config) -> bool:
    return bool(
        cfg.io_csr_satp_changed
        or cfg.io_csr_vsatp_changed
        or cfg.io_csr_hgatp_changed
        or cfg.io_csr_priv_virtChanged
    )


def stage_code(cfg: Config, virt: int) -> int:
    if not virt:
        return 0
    vs = cfg.io_csr_vsatp_mode
    hg = cfg.io_csr_hgatp_mode
    if vs != 0 and hg != 0:
        return 3
    if vs == 0:
        return 2
    return 1


def translation_enabled(cfg: Config, virt: int) -> bool:
    if cfg.io_csr_priv_dmode == 3:
        return False
    if not virt:
        return cfg.io_csr_satp_mode in (8, 9)
    return cfg.io_csr_vsatp_mode in (8, 9) or cfg.io_csr_hgatp_mode in (8, 9)


def fill_vpn(fill: Fill) -> int:
    stage = fill.io_ptw_resp_bits_s2xlate
    if stage == 2:
        return fill.io_ptw_resp_bits_s2_entry_tag & S2_TAG_MASK
    return (
        ((fill.io_ptw_resp_bits_s1_entry_tag << 3) | (fill.io_ptw_resp_bits_s1_addr_low & 7))
        & VPN_MASK
    )


def _s1_valididx_mask(fill: Fill) -> int:
    mask = 0
    for i in range(8):
        if getattr(fill, f"io_ptw_resp_bits_s1_valididx_{i}"):
            mask |= 1 << i
    return mask


def _s1_match(fill: Fill, vpn: int) -> bool:
    tag = (vpn >> 3) & S1_TAG_MASK
    if fill.io_ptw_resp_bits_s1_entry_tag != tag:
        return False
    level = fill.io_ptw_resp_bits_s1_entry_level
    n = fill.io_ptw_resp_bits_s1_entry_n
    if level == 0 and n == 0:
        if fill.io_ptw_resp_bits_s1_addr_low != (vpn & 7):
            return False
        if not ((_s1_valididx_mask(fill) >> (vpn & 7)) & 1):
            return False
    return True


def _s2_match(fill: Fill, vpn: int) -> bool:
    return fill.io_ptw_resp_bits_s2_entry_tag == (vpn & S2_TAG_MASK)


def fill_matches_query(fill: Fill, vaddr: int, cfg: Config, virt: int) -> bool:
    """Independent P-WALK return/query match (stage + context + address)."""
    vpn = (vaddr >> 12) & VPN_MASK
    stage = stage_code(cfg, virt)
    if fill.io_ptw_resp_bits_s2xlate != stage:
        return False
    vmid_cfg = cfg.io_csr_hgatp_vmid & 0x3FFF
    if stage == 0:
        if not _s1_match(fill, vpn):
            return False
        return bool(
            fill.io_ptw_resp_bits_s1_entry_asid == cfg.io_csr_satp_asid
            or fill.io_ptw_resp_bits_s1_entry_perm_g
        )
    if stage == 1:
        if not _s1_match(fill, vpn):
            return False
        if fill.io_ptw_resp_bits_s1_entry_vmid != vmid_cfg:
            return False
        return bool(
            fill.io_ptw_resp_bits_s1_entry_asid == cfg.io_csr_vsatp_asid
            or fill.io_ptw_resp_bits_s1_entry_perm_g
        )
    if stage == 2:
        if not _s2_match(fill, vpn):
            return False
        return bool(fill.io_ptw_resp_bits_s2_entry_vmid == vmid_cfg)
    if not _s1_match(fill, vpn) or not _s2_match(fill, vpn):
        return False
    if fill.io_ptw_resp_bits_s1_entry_vmid != vmid_cfg:
        return False
    if fill.io_ptw_resp_bits_s2_entry_vmid != vmid_cfg:
        return False
    return bool(
        fill.io_ptw_resp_bits_s1_entry_asid == cfg.io_csr_vsatp_asid
        or fill.io_ptw_resp_bits_s1_entry_perm_g
    )


class TLB3CoverageTracker:
    """Sample COV-DATA/WALK/TABLE from the real TLB_3 port transactions."""

    def __init__(self, groups: Mapping[str, Any], coverage_module: Any) -> None:
        self.groups = groups
        self._cov = coverage_module
        self.cfg_last: Config = Config()
        self.cfg_prev2: Config = Config()
        self.fence_prev: Fence = Fence()
        self.fence_prev2: Fence = Fence()
        self.prev_fill_valid = False
        self.prev_fill: Optional[Fill] = None
        self.any_fill = False
        self.prev_queries: Tuple[Query, ...] = ()
        self.entries: List[Fill] = []
        self.last_fill_by_vpn: Dict[int, Fill] = {}
        self.last_fill_gate_by_vpn: Dict[int, str] = {}
        self.need_gpa = False
        self.need_gpa_vpn: Optional[int] = None
        self.need_gpa_stage: Optional[int] = None
        self.need_gpa_count = 0
        self._gpa_arrived = False
        self.pending_invalidate_kind: Optional[str] = None
        self.pending_replace_event: Optional[str] = None
        self.pending_reset_event: Optional[str] = None

    # ------------------------------------------------------------------
    # lifecycle
    # ------------------------------------------------------------------
    def on_reset(self, cfg: Config) -> None:
        concurrent = bool(
            self.prev_fill_valid
            or self.fence_prev.io_sfence_valid
            or self.fence_prev2.io_sfence_valid
        )
        had_entries = bool(self.entries)
        had_gpa = self.need_gpa
        if concurrent:
            self.pending_reset_event = "reset_concurrent_recover"
        elif (had_entries or had_gpa) and self.pending_reset_event is None:
            self.pending_reset_event = "reset_clear"
        if had_gpa:
            self._emit_walk_event("reset_clear")
        self.entries = []
        self.last_fill_by_vpn = {}
        self.last_fill_gate_by_vpn = {}
        self.need_gpa = False
        self.need_gpa_vpn = None
        self.need_gpa_stage = None
        self.need_gpa_count = 0
        self._gpa_arrived = False
        self.prev_fill_valid = False
        self.prev_fill = None
        self.any_fill = False
        self.fence_prev = Fence()
        self.fence_prev2 = Fence()
        self.prev_queries = ()
        self.cfg_last = cfg
        self.cfg_prev2 = cfg

    # ------------------------------------------------------------------
    # helpers
    # ------------------------------------------------------------------
    def _emit_walk_event(self, event: str) -> None:
        if not self.groups:
            return
        self._cov.sample_walk_coverage(
            self.groups["COV-WALK"],
            walk_result="not_required",
            walk_kind="none",
            walk_get_gpa=0,
            walk_from_hw_prefetch=0,
            walk_stage=0,
            bypass_result="no_match",
            request_hw_prefetch=0,
            return_interval="none",
            suppression_reason="none",
            gpa_event=event,
        )

    def _table_state(self) -> str:
        count = len(self.entries)
        if count == 0:
            return "empty"
        if count >= 48:
            return "full"
        return "partial"

    def _matching_entries(self, vaddr: int, cfg: Config, virt: int) -> List[Fill]:
        return [
            entry
            for entry in self.entries
            if fill_matches_query(entry, vaddr, cfg, virt)
        ]

    def _classify_fill_gate(
        self,
        fill: Fill,
        cfg_pre2: Config,
        fence_delayed: Fence,
        need_gpa_wire: bool,
    ) -> str:
        if fill.io_ptw_resp_bits_getGpa:
            return "getgpa"
        if self.need_gpa or need_gpa_wire:
            return "need_gpa"
        if fence_delayed.io_sfence_valid:
            return "sfence"
        if _cfg_changed(cfg_pre2):
            return "changed"
        return "allow"

    def _clear_entries_for_fence(
        self, fence: Fence, cfg_resp: Config, cfg_pre2: Config
    ) -> str:
        vmid_cfg = cfg_resp.io_csr_hgatp_vmid & 0x3FFF
        if fence.io_sfence_bits_hv:
            kind = "hfencev"
            keep = []
            for entry in self.entries:
                stage = entry.io_ptw_resp_bits_s2xlate
                if stage == 0:
                    keep.append(entry)
                    continue
                evmid = (
                    entry.io_ptw_resp_bits_s2_entry_vmid
                    if stage == 2
                    else entry.io_ptw_resp_bits_s1_entry_vmid
                )
                if fence.io_sfence_bits_rs2:
                    cleared = evmid == vmid_cfg
                else:
                    cleared = (
                        evmid == vmid_cfg
                        and not entry.io_ptw_resp_bits_s1_entry_perm_g
                        and entry.io_ptw_resp_bits_s1_entry_asid
                        == fence.io_sfence_bits_id
                    )
                if not cleared:
                    keep.append(entry)
            self.entries = keep
            return kind
        if fence.io_sfence_bits_hg:
            kind = "hfenceg"
            keep = []
            for entry in self.entries:
                stage = entry.io_ptw_resp_bits_s2xlate
                if stage == 0:
                    keep.append(entry)
                    continue
                if fence.io_sfence_bits_rs2:
                    cleared = True
                else:
                    evmid = (
                        entry.io_ptw_resp_bits_s2_entry_vmid
                        if stage == 2
                        else entry.io_ptw_resp_bits_s1_entry_vmid
                    )
                    cleared = evmid == (fence.io_sfence_bits_id & 0x3FFF)
                if not cleared:
                    keep.append(entry)
            self.entries = keep
            return kind
        # Normal sfence.
        broad = bool(
            fence.io_sfence_bits_rs1
            or cfg_pre2.io_csr_priv_fenceVirt
            or (cfg_pre2.io_csr_mbmc_BME and not cfg_pre2.io_csr_mbmc_CMODE)
        )
        if broad:
            self.entries = [
                e for e in self.entries if e.io_ptw_resp_bits_s2xlate != 0
            ]
            return "sfence_broad"
        fence_vpn = (fence.io_sfence_bits_addr >> 12) & VPN_MASK
        keep = []
        for entry in self.entries:
            if entry.io_ptw_resp_bits_s2xlate != 0:
                keep.append(entry)
                continue
            evpn = fill_vpn(entry)
            if evpn != fence_vpn:
                keep.append(entry)
                continue
            if fence.io_sfence_bits_rs2:
                cleared = True
            else:
                cleared = (
                    not entry.io_ptw_resp_bits_s1_entry_perm_g
                    and entry.io_ptw_resp_bits_s1_entry_asid
                    == fence.io_sfence_bits_id
                )
            if not cleared:
                keep.append(entry)
        self.entries = keep
        return "sfence_page"

    # ------------------------------------------------------------------
    # coverage sampling
    # ------------------------------------------------------------------
    def _sample_data_lane(
        self,
        *,
        query: Query,
        result: Any,
        protect: Any,
        cfg_resp: Config,
        virt: int,
        translate: bool,
        stage: int,
        bypass_match: bool,
        fill: Optional[Fill],
        fill_valid: bool,
    ) -> None:
        if not self.groups:
            return
        dmode_val = protect.mode
        dmode = DMODE_NAMES.get(dmode_val, "user")
        if not translate:
            outcome = "direct"
            exception_type = "none"
            page_level = 0
            pbmt_route = "s1"
            bypass_priority = "table"
        else:
            if result.miss:
                outcome = "miss"
            elif result.af_ld:
                outcome = "af"
            elif result.pf_ld:
                outcome = "pf"
            elif result.gpf_ld:
                outcome = "gpf"
            else:
                outcome = "success"
            exception_type = (
                outcome if outcome in ("af", "pf", "gpf") else "none"
            )
            # Locate the fill that produced the response (bypass or table entry).
            chosen = None
            if bypass_match and fill is not None:
                chosen = fill
            else:
                vpn = (query.vaddr >> 12) & VPN_MASK
                for entry in self.entries:
                    if fill_matches_query(entry, query.vaddr, cfg_resp, virt):
                        chosen = entry
                        break
                if chosen is None:
                    chosen = self.last_fill_by_vpn.get(vpn)
            if chosen is None:
                page_level = 0
                s1_pbmt = 0
                s2_pbmt = 0
            else:
                if stage == 2:
                    lvl = chosen.io_ptw_resp_bits_s2_entry_level
                else:
                    lvl = chosen.io_ptw_resp_bits_s1_entry_level
                page_level = lvl if lvl in (0, 1, 2) else 0
                s1_pbmt = chosen.io_ptw_resp_bits_s1_entry_pbmt
                s2_pbmt = chosen.io_ptw_resp_bits_s2_entry_pbmt
            if stage in (0, 1):
                pbmt_route = "s1"
            elif stage == 2:
                pbmt_route = "s2"
            else:
                pbmt_route = (
                    "joint_s1_priority" if s1_pbmt else "joint_s2_fallback"
                )
            bypass_priority = "bypass" if bypass_match else "table"
        self._cov.sample_data_coverage(
            self.groups["COV-DATA"],
            translation_enabled=int(translate),
            outcome=outcome,
            exception_type=exception_type,
            stage=stage,
            mxr=int(cfg_resp.io_csr_priv_mxr),
            page_level=page_level,
            pbmt_route=pbmt_route,
            bypass_priority=bypass_priority,
            dmode=dmode,
        )

    def _sample_walk_lane(
        self,
        *,
        query: Query,
        result: Any,
        walk: Any,
        cfg_resp: Config,
        virt: int,
        translate: bool,
        stage: int,
        bypass_result: str,
        fill_valid: bool,
        fill_match: bool,
        return_interval: str,
        pending: Pending,
        gpa_event: str,
        need_gpa_before: bool,
        need_gpa_vpn: Optional[int],
        need_gpa_stage: Optional[int],
        prev_fill_match: bool,
    ) -> None:
        if not self.groups:
            return
        if walk.valid:
            walk_result = "issued"
        elif result.miss:
            walk_result = "suppressed"
        else:
            walk_result = "not_required"
        gpf_like = bool(
            result.miss
            and result.gpf_ld
            and stage != 2
            and not query.from_hw_prefetch
        )
        if gpf_like:
            walk_kind = "gpf_miss"
        elif result.miss:
            walk_kind = "normal_miss"
        else:
            walk_kind = "none"
        if walk_result == "issued":
            suppression_reason = "none"
        elif walk_result == "suppressed":
            if fill_valid and fill_match:
                suppression_reason = "current_return"
            elif self.prev_fill_valid and prev_fill_match:
                suppression_reason = "previous_return"
            elif not pending.is_none and gpf_like:
                suppression_reason = "pending_replay"
            elif need_gpa_before:
                vpn = (query.vaddr >> 12) & VPN_MASK
                if vpn != need_gpa_vpn or stage != need_gpa_stage:
                    suppression_reason = "gpa_other_page_or_stage"
                else:
                    suppression_reason = "none"
            else:
                suppression_reason = "none"
        else:
            # Fill in the query cycle covers the response (previous return).
            suppression_reason = (
                "previous_return" if (fill_valid and fill_match) else "none"
            )
        self._cov.sample_walk_coverage(
            self.groups["COV-WALK"],
            walk_result=walk_result,
            walk_kind=walk_kind,
            walk_get_gpa=int(walk.get_gpa),
            walk_from_hw_prefetch=int(walk.from_hw_prefetch),
            walk_stage=int(walk.s2xlate),
            bypass_result=bypass_result,
            request_hw_prefetch=int(query.from_hw_prefetch),
            return_interval=return_interval,
            suppression_reason=suppression_reason,
            gpa_event=gpa_event,
        )

    def _sample_table_requery(
        self,
        *,
        query: Query,
        result: Any,
        cfg_resp: Config,
        virt: int,
        matches: int,
    ) -> None:
        if not self.groups:
            return
        state = self._table_state()
        vpn = (query.vaddr >> 12) & VPN_MASK
        multihit = matches >= 2 and bool(result.miss)
        if multihit:
            outcome = "multihit_clear"
        elif result.miss:
            outcome = "miss"
        else:
            outcome = "hit"
        write_gate = self.last_fill_gate_by_vpn.get(vpn, "allow")
        if multihit:
            replace_event = "multihit_clear"
            self.pending_replace_event = None
        elif self.pending_replace_event is not None:
            replace_event = self.pending_replace_event
            self.pending_replace_event = None
        elif outcome == "hit":
            replace_event = "touch_update"
        else:
            replace_event = "none"
        if self.pending_invalidate_kind is not None:
            invalidate_kind = self.pending_invalidate_kind
            self.pending_invalidate_kind = None
        else:
            invalidate_kind = "none"
        if self.pending_reset_event is not None:
            reset_event = self.pending_reset_event
            self.pending_reset_event = None
        else:
            reset_event = "none"
        self._cov.sample_table_coverage(
            self.groups["COV-TABLE"],
            table_state=state,
            requery_outcome=outcome,
            write_gate=write_gate,
            invalidate_kind=invalidate_kind,
            replace_event=replace_event,
            reset_event=reset_event,
        )
        if multihit:
            self.entries = [
                e
                for e in self.entries
                if not fill_matches_query(e, query.vaddr, cfg_resp, virt)
            ]

    # ------------------------------------------------------------------
    # probe sampling (response-cycle fill, pre-edge snapshot)
    # ------------------------------------------------------------------
    def observe_probe(
        self,
        *,
        fill: Fill,
        cfg: Config,
        pending: Pending,
        snapshot: Any,
    ) -> None:
        if not self.groups:
            return
        cfg_resp = self.cfg_last
        virt = self.cfg_prev2.io_csr_priv_virt
        fill_valid = bool(fill.io_ptw_resp_valid)
        by_lane = {q.lane: q for q in self.prev_queries}
        for lane in LANES:
            query = by_lane.get(lane)
            if query is None:
                continue
            result = snapshot.result(lane)
            walk = snapshot.walk(lane)
            if not result.valid:
                continue
            translate = translation_enabled(cfg_resp, virt)
            stage = stage_code(cfg_resp, virt)
            match = bool(
                fill_valid and translate and fill_matches_query(fill, query.vaddr, cfg_resp, virt)
            )
            bypass_result = "no_match"
            if fill_valid and translate:
                bypass_result = "match" if match else "mismatch"
            return_interval = "same_cycle" if fill_valid else (
                "previous_cycle" if self.prev_fill_valid else (
                    "two_or_more" if self.any_fill else "none"
                )
            )
            self._sample_walk_lane(
                query=query,
                result=result,
                walk=walk,
                cfg_resp=cfg_resp,
                virt=virt,
                translate=translate,
                stage=stage,
                bypass_result=bypass_result,
                fill_valid=fill_valid,
                fill_match=match,
                return_interval=return_interval,
                pending=pending,
                gpa_event="none",
                need_gpa_before=self.need_gpa,
                need_gpa_vpn=self.need_gpa_vpn,
                need_gpa_stage=self.need_gpa_stage,
                prev_fill_match=False,
            )

    # ------------------------------------------------------------------
    # main per-edge observation
    # ------------------------------------------------------------------
    def observe(
        self,
        *,
        queries: Tuple[Query, ...],
        fill: Optional[Fill],
        fence: Optional[Fence],
        redirect: Optional[Redirect],
        cfg: Config,
        pending: Pending,
        snapshot: Any,
    ) -> None:
        cfg_resp = self.cfg_last
        cfg_pre2 = self.cfg_prev2
        fence_delayed = self.fence_prev2
        virt = cfg_pre2.io_csr_priv_virt
        fill_valid = bool(fill is not None and fill.io_ptw_resp_valid)
        fill_obj = fill if fill_valid else None
        fence_obj = fence if fence is not None else Fence()
        redirect_valid = bool(redirect is not None and redirect.io_redirect_valid)
        need_gpa_before = self.need_gpa
        need_gpa_vpn_before = self.need_gpa_vpn
        need_gpa_stage_before = self.need_gpa_stage

        by_lane = {q.lane: q for q in queries}
        valid_lane_queries = [
            q for q in queries if snapshot.result(q.lane).valid
        ]
        translate = translation_enabled(cfg_resp, virt)
        stage = stage_code(cfg_resp, virt)

        # Bypass matching per lane.
        bypass_match_by_lane: Dict[int, bool] = {}
        prev_fill_match_by_lane: Dict[int, bool] = {}
        for query in valid_lane_queries:
            if fill_valid and translate:
                bypass_match_by_lane[query.lane] = fill_matches_query(
                    fill_obj, query.vaddr, cfg_resp, virt
                )
            else:
                bypass_match_by_lane[query.lane] = False
            if self.prev_fill_valid and self.prev_fill is not None and translate:
                prev_fill_match_by_lane[query.lane] = fill_matches_query(
                    self.prev_fill, query.vaddr, cfg_resp, virt
                )
            else:
                prev_fill_match_by_lane[query.lane] = False

        # Determine GPF candidates for need_gpa wire (used by fill write gate).
        gpf_candidates = []
        for query in valid_lane_queries:
            result = snapshot.result(query.lane)
            if (
                translate
                and result.miss
                and result.gpf_ld
                and stage != 2
                and not query.from_hw_prefetch
                and not bypass_match_by_lane.get(query.lane, False)
            ):
                gpf_candidates.append(query)
        need_gpa_wire = bool(gpf_candidates)

        # Return interval relative to this response cycle.
        if fill_valid:
            return_interval = "same_cycle"
        elif self.prev_fill_valid:
            return_interval = "previous_cycle"
        elif self.any_fill:
            return_interval = "two_or_more"
        else:
            return_interval = "none"

        # ----- GPA events for this step -----
        gpa_event_by_lane: Dict[int, str] = {}
        new_need_gpa = self.need_gpa
        new_need_gpa_vpn = self.need_gpa_vpn
        new_need_gpa_stage = self.need_gpa_stage
        new_count = self.need_gpa_count
        gpa_arrived = self._gpa_arrived
        # Matching getGpa return for occupied record.
        if (
            fill_valid
            and fill_obj.io_ptw_resp_bits_getGpa
            and need_gpa_before
            and need_gpa_vpn_before is not None
        ):
            f_vpn = fill_vpn(fill_obj)
            f_stage = fill_obj.io_ptw_resp_bits_s2xlate
            if f_vpn == need_gpa_vpn_before and f_stage == need_gpa_stage_before:
                gpa_arrived = True
                new_count = 0
        # Count increments on other getGpa returns while occupied.
        if (
            fill_valid
            and fill_obj.io_ptw_resp_bits_getGpa
            and need_gpa_before
            and not gpa_arrived
        ):
            if new_count == 511:
                new_need_gpa = False
                new_need_gpa_vpn = None
                new_need_gpa_stage = None
                new_count = 0
                self._emit_walk_event("count_full")
            else:
                new_count += 1

        # Query-driven GPA events.
        for query in valid_lane_queries:
            result = snapshot.result(query.lane)
            vpn = (query.vaddr >> 12) & VPN_MASK
            lane = query.lane
            matches = self._matching_entries(query.vaddr, cfg_resp, virt) if translate else []
            if need_gpa_before and translate:
                if len(matches) >= 2 and result.miss:
                    gpa_event_by_lane[lane] = "release_multihit"
                    new_need_gpa = False
                    new_need_gpa_vpn = None
                    new_need_gpa_stage = None
                    new_count = 0
                    gpa_arrived = False
                elif vpn == need_gpa_vpn_before and stage == need_gpa_stage_before:
                    if not result.miss and result.gpf_ld:
                        gpa_event_by_lane[lane] = "release_match_return"
                        new_need_gpa = False
                        new_need_gpa_vpn = None
                        new_need_gpa_stage = None
                        new_count = 0
                        gpa_arrived = False
                    elif not result.miss and bypass_match_by_lane.get(lane, False):
                        gpa_event_by_lane[lane] = "release_fast_bypass"
                        new_need_gpa = False
                        new_need_gpa_vpn = None
                        new_need_gpa_stage = None
                        new_count = 0
                        gpa_arrived = False
        # New registrations when unoccupied.
        if not need_gpa_before and gpf_candidates and translate:
            if len(gpf_candidates) > 1:
                winner = max(gpf_candidates, key=lambda q: q.lane)
                gpa_event_by_lane[winner.lane] = "priority_select"
            else:
                winner = gpf_candidates[0]
                gpa_event_by_lane[winner.lane] = f"register_lane{winner.lane}"
            new_need_gpa = True
            new_need_gpa_vpn = (winner.vaddr >> 12) & VPN_MASK
            new_need_gpa_stage = stage
            new_count = 0
            gpa_arrived = False

        # ----- Sample COV-DATA and COV-WALK per valid response lane -----
        for query in valid_lane_queries:
            result = snapshot.result(query.lane)
            walk = snapshot.walk(query.lane)
            protect = snapshot.protect(query.lane)
            match = bypass_match_by_lane.get(query.lane, False)
            if fill_valid and translate:
                bypass_result = "match" if match else "mismatch"
            else:
                bypass_result = "no_match"
            self._sample_data_lane(
                query=query,
                result=result,
                protect=protect,
                cfg_resp=cfg_resp,
                virt=virt,
                translate=translate,
                stage=stage,
                bypass_match=match,
                fill=fill_obj,
                fill_valid=fill_valid,
            )
            self._sample_walk_lane(
                query=query,
                result=result,
                walk=walk,
                cfg_resp=cfg_resp,
                virt=virt,
                translate=translate,
                stage=stage,
                bypass_result=bypass_result,
                fill_valid=fill_valid,
                fill_match=match,
                return_interval=return_interval,
                pending=pending,
                gpa_event=gpa_event_by_lane.get(query.lane, "none"),
                need_gpa_before=need_gpa_before,
                need_gpa_vpn=need_gpa_vpn_before,
                need_gpa_stage=need_gpa_stage_before,
                prev_fill_match=prev_fill_match_by_lane.get(query.lane, False),
            )

        # ----- Sample COV-TABLE for isolated requeries -----
        for query in valid_lane_queries:
            if not translate:
                continue
            if bypass_match_by_lane.get(query.lane, False):
                continue
            result = snapshot.result(query.lane)
            matches = self._matching_entries(query.vaddr, cfg_resp, virt)
            self._sample_table_requery(
                query=query,
                result=result,
                cfg_resp=cfg_resp,
                virt=virt,
                matches=len(matches),
            )

        # ----- Fill write gate + table model update -----
        if fill_valid:
            gate = self._classify_fill_gate(
                fill_obj, cfg_pre2, fence_delayed, need_gpa_wire
            )
            vpn = fill_vpn(fill_obj)
            self.last_fill_gate_by_vpn[vpn] = gate
            self.last_fill_by_vpn[vpn] = fill_obj
            if gate == "allow":
                if len(self.entries) == 0:
                    self.pending_replace_event = "empty_accept"
                if len(self.entries) >= 48:
                    self.entries.pop(0)
                    self.pending_replace_event = "full_replace"
                self.entries.append(fill_obj)

        # ----- Delayed fence clearing -----
        if fence_delayed.io_sfence_valid:
            kind = self._clear_entries_for_fence(
                fence_delayed, cfg_resp, cfg_pre2
            )
            self.pending_invalidate_kind = kind

        # ----- Delayed changed flags -----
        if _cfg_changed(cfg_pre2) and not fence_delayed.io_sfence_valid:
            self.pending_invalidate_kind = "changed_no_clear"

        # ----- Redirect effects -----
        if redirect_valid:
            if not cfg_resp.io_csr_pfRefresh_enable:
                self.pending_invalidate_kind = "redirect_off"
            elif fill_valid:
                self.pending_invalidate_kind = "same_way_overlap"

        # ----- Update GPA state -----
        self.need_gpa = new_need_gpa
        self.need_gpa_vpn = new_need_gpa_vpn
        self.need_gpa_stage = new_need_gpa_stage
        self.need_gpa_count = new_count
        self._gpa_arrived = gpa_arrived

        # ----- Advance input history -----
        self.cfg_prev2 = self.cfg_last
        self.cfg_last = cfg
        self.fence_prev2 = self.fence_prev
        self.fence_prev = fence_obj
        self.prev_fill_valid = fill_valid
        self.prev_fill = fill_obj
        if fill_valid:
            self.any_fill = True
        self.prev_queries = tuple(queries)
