"""Functional coverage monitor wired to the real PTW cycle loop.

The monitor observes the same per-edge DUT snapshot and driven inputs used by
``PtwEnv`` (and the transaction logs committed on each edge) and samples the
formal covergroups defined in ``ut_project/coverage.py``.  Every sample is a
classification of an actually observed DUT event: acceptance, target request /
return handshake, delivery, cancel shape, wait cycle or perf event.  It never
drives the DUT and never changes comparison results.
"""

from __future__ import annotations

from suites.memblock.mmu.testbenches.ptw import coverage as cov

MASK36 = (1 << 36) - 1
MASK38 = (1 << 38) - 1
MASK44 = (1 << 44) - 1

H_RESP_FIELD_MAP = {
    "tag": "io_hptw_resp_bits_h_resp_entry_tag",
    "vmid": "io_hptw_resp_bits_h_resp_entry_vmid",
    "n": "io_hptw_resp_bits_h_resp_entry_n",
    "pbmt": "io_hptw_resp_bits_h_resp_entry_pbmt",
    "ppn": "io_hptw_resp_bits_h_resp_entry_ppn",
    "perm_d": "io_hptw_resp_bits_h_resp_entry_perm_d",
    "perm_a": "io_hptw_resp_bits_h_resp_entry_perm_a",
    "perm_x": "io_hptw_resp_bits_h_resp_entry_perm_x",
    "perm_w": "io_hptw_resp_bits_h_resp_entry_perm_w",
    "perm_r": "io_hptw_resp_bits_h_resp_entry_perm_r",
    "level": "io_hptw_resp_bits_h_resp_entry_level",
    "gpf": "io_hptw_resp_bits_h_resp_gpf",
    "gaf": "io_hptw_resp_bits_h_resp_gaf",
}

ENTRY_COMPARE_FIELDS = (
    "tag", "asid", "vmid", "n", "pbmt",
    "perm_d", "perm_a", "perm_g", "perm_u", "perm_x", "perm_w", "perm_r",
    "level", "v", "ppn", "ppn_low", "pf", "cf",
)

PERF_EVENT_BINS = {
    0: "perf0_req_accept",
    1: "perf1_busy",
    2: "perf2_idle",
    3: "perf3_resp_backpressure",
    4: "perf4_mem_req_accept",
    5: "perf5_mem_inflight",
    6: "perf6_mem_req_backpressure",
}


def _pte_bits(pte: int) -> dict[str, int]:
    return {
        "n": (pte >> 63) & 1,
        "pbmt": (pte >> 61) & 3,
        "reserved": (pte >> 54) & 0x7F,
        "ppn_high": (pte >> 46) & 0xFF,
        "ppn": (pte >> 10) & MASK36,
        "d": (pte >> 7) & 1,
        "a": (pte >> 6) & 1,
        "g": (pte >> 5) & 1,
        "u": (pte >> 4) & 1,
        "x": (pte >> 3) & 1,
        "w": (pte >> 2) & 1,
        "r": (pte >> 1) & 1,
        "v": pte & 1,
    }


def _pte_fault_reasons(pte: int, level: int, pbmte_enabled: int) -> dict[str, bool]:
    f = _pte_bits(pte)
    r, w, x, v = f["r"], f["w"], f["x"], f["v"]
    is_leaf = bool(r or w or x)
    return {
        "reserved": f["reserved"] != 0,
        "pbmt3": f["pbmt"] == 3,
        "pbmt_disabled": (not pbmte_enabled) and f["pbmt"] in (1, 2),
        "v0": v == 0,
        "write_only": v == 1 and w == 1 and r == 0 and x == 0,
        "nonleaf_u_a_d_n": (not is_leaf) and v == 1 and bool(f["u"] or f["a"] or f["d"] or f["n"]),
        "nonleaf_pbmt": (not is_leaf) and v == 1 and f["pbmt"] != 0,
        "leaf_align1": is_leaf and v == 1 and level == 1 and (f["ppn"] & 0x1FF) != 0,
        "leaf_align2": is_leaf and v == 1 and level == 2 and (f["ppn"] & 0x3FFFF) != 0,
        "leaf_align3": is_leaf and v == 1 and level == 3 and (f["ppn"] & 0x7FFFFFF) != 0,
        "n_not_level0": f["n"] == 1 and level != 0,
        "n_low4_not_8": f["n"] == 1 and level == 0 and (f["ppn"] & 0xF) != 0x8,
    }


def _pte_fault(pte: int, level: int, pbmte_enabled: int) -> int:
    f = _pte_bits(pte)
    r, w, x, v = f["r"], f["w"], f["x"], f["v"]
    is_leaf = bool(r or w or x)
    fault = bool(
        f["reserved"] != 0
        or f["pbmt"] == 3
        or ((not pbmte_enabled) and f["pbmt"] != 0)
    )
    if (not is_leaf) and v:
        if f["u"] or f["a"] or f["d"] or f["n"] or f["pbmt"] != 0:
            fault = True
    else:
        if not v:
            fault = True
        if (not r) and w:
            fault = True
        if f["n"] and ((f["ppn"] & 0xF) != 0x8 or level != 0):
            fault = True
        if is_leaf and v:
            if level == 1 and (f["ppn"] & 0x1FF) != 0:
                fault = True
            if level == 2 and (f["ppn"] & 0x3FFFF) != 0:
                fault = True
            if level == 3 and (f["ppn"] & 0x7FFFFFF) != 0:
                fault = True
    return int(fault)


def _is_clean_leaf(pte: int, level: int, pbmte_enabled: int) -> bool:
    f = _pte_bits(pte)
    return (
        bool(f["r"] or f["w"] or f["x"])
        and f["v"] == 1
        and _pte_fault(pte, level, pbmte_enabled) == 0
    )


def _is_clean_nonleaf(pte: int, level: int, pbmte_enabled: int) -> bool:
    f = _pte_bits(pte)
    return (
        (not (f["r"] or f["w"] or f["x"]))
        and f["v"] == 1
        and _pte_fault(pte, level, pbmte_enabled) == 0
    )


def _stage1_guest_ppn(entry, slot: int) -> int:
    idx = slot & 0x7
    level = entry.level
    ppn = entry.ppn & ((1 << 41) - 1)
    tag = entry.tag
    if level == 0:
        if entry.n:
            return (((ppn >> 1) << 4) | ((tag & 1) << 3) | idx) & MASK44
        return ((ppn << 3) | (entry.ppn_low & 0x7)) & MASK44
    if level == 1:
        return (((ppn >> 6) << 9) | ((tag & 0x3F) << 3) | idx) & MASK44
    if level == 2:
        return (((ppn >> 15) << 18) | ((tag & 0x7FFF) << 3) | idx) & MASK44
    return (((ppn >> 24) << 27) | ((tag & 0xFFFFFF) << 3) | idx) & MASK44


class PtwCoverageMonitor:
    """Per-edge functional coverage sampler for the PTW environment."""

    def __init__(self, groups=None):
        self.groups = groups
        self.seq = 0
        self.ctx = None
        self.state = "idle"
        self.prev_reset = 0
        self.prev_delivery = None
        self.cancelled_recently = False
        self.pending_cancel_shape = False
        self.prev_bm_req = None
        self.prev_ll = None
        self.prev_resp = None
        self.perf_history: list[dict] = []
        self.ev5_state = 0
        self.wait_run = {ch: 0 for ch in ("req", "mem", "bm", "h", "ll", "resp")}
        self.flush_seen_in_inflight = False
        self.prev_mpbmte = 0
        self.prev_hpbmte = 0
        self.prev_bme = 0
        self.prev_cmode = 0

    # -- reset notification ------------------------------------------------
    def note_reset(self):
        """Called when the environment performs an out-of-band setup reset."""
        self.ctx = None
        self.state = "idle"
        self.prev_reset = 0
        self.prev_delivery = None
        self.pending_cancel_shape = False
        self.prev_bm_req = None
        self.prev_ll = None
        self.prev_resp = None
        self.perf_history.clear()
        self.ev5_state = 0
        self.wait_run = {ch: 0 for ch in self.wait_run}
        self.flush_seen_in_inflight = False

    # -- emit helpers -----------------------------------------------------
    def _emit_accept(self, **kw):
        cov.sample_accept(self.groups, **kw)

    def _emit_walk(self, **kw):
        cov.sample_walk(self.groups, **kw)

    def _emit_result(self, **kw):
        cov.sample_result(self.groups, **kw)

    def _emit_control(self, **kw):
        cov.sample_control(self.groups, **kw)

    def _emit_boundary(self, **kw):
        cov.sample_boundary(self.groups, **kw)

    # -- observation entry ------------------------------------------------
    def observe(self, env, pre, driven, edge_index, counts_before):
        seq = self.seq
        self.seq += 1

        def out(name):
            return pre[name].as_int()

        def new(key):
            return getattr(env, key)[counts_before[key]:]

        req_in = driven["req"]
        ctrl = driven["control"]
        mem_in = driven["mem"]
        h_in = driven["h"]
        pmp_in = driven["pmp"]
        bm_in = driven["bitmap"]
        ll_in = driven["ll"]
        resp_in = driven["resp"]

        new_accepts = new("req_accepts")
        new_resps = new("responses")
        new_lls = new("ll_transfers")
        new_mem_reqs = new("mem_requests")
        new_h_reqs = new("h_requests")
        new_bm_reqs = new("bitmap_requests")

        reset_edge = ctrl.get("reset", 0) == 1
        reset_asserted = reset_edge and not self.prev_reset
        flush_pins = [
            name
            for name in (
                "io_sfence_valid",
                "io_csr_satp_changed",
                "io_csr_vsatp_changed",
                "io_csr_hgatp_changed",
                "io_csr_priv_virtChanged",
            )
            if ctrl.get(name, 0) == 1
        ]
        flush_edge = bool(flush_pins) and not reset_edge

        if self.ctx is not None:
            acc_csr = self.ctx["csr_accept"]
            if ctrl.get("io_csr_mPBMTE", 0) != acc_csr.get("io_csr_mPBMTE", 0):
                self.ctx["mpbmte_changed"] = True
            if ctrl.get("io_csr_hPBMTE", 0) != acc_csr.get("io_csr_hPBMTE", 0):
                self.ctx["hpbmte_changed"] = True
            if ctrl.get("io_csr_mbmc_BME", 0) != acc_csr.get("io_csr_mbmc_BME", 0):
                self.ctx["bme_changed"] = True
            if ctrl.get("io_csr_mbmc_CMODE", 0) != acc_csr.get("io_csr_mbmc_CMODE", 0):
                self.ctx["cmode_changed"] = True
            if pmp_in.get("io_pmp_resp_ld", 0) == 1:
                self.ctx["pmp_ld_seen"] = True
            if pmp_in.get("io_pmp_resp_mmio", 0) == 1:
                self.ctx["pmp_mmio_seen"] = True

        req_ready = out("io_req_ready")
        req_valid = req_in.get("io_req_valid", 0)
        resp_valid = out("io_resp_valid")
        resp_ready = resp_in.get("io_resp_ready", 0)
        mem_req_valid = out("io_mem_req_valid")
        mem_req_ready = mem_in.get("io_mem_req_ready", 0)
        mem_resp_valid = mem_in.get("io_mem_resp_valid", 0)
        h_req_valid = out("io_hptw_req_valid")
        h_req_ready = h_in.get("io_hptw_req_ready", 0)
        h_resp_valid = h_in.get("io_hptw_resp_valid", 0)
        bm_req_valid = out("io_bitmap_req_valid")
        bm_req_ready = bm_in.get("io_bitmap_req_ready", 0)
        bm_resp_valid = bm_in.get("io_bitmap_resp_valid", 0)
        bm_resp_ready = out("io_bitmap_resp_ready")
        ll_valid = out("io_llptw_valid")
        ll_ready = ll_in.get("io_llptw_ready", 0)

        if reset_edge:
            self.ev5_state = 0
        ev4 = 1 if (mem_req_valid and mem_req_ready) else 0
        ev5_before = self.ev5_state
        ev = [
            1 if (req_ready and req_valid) else 0,
            1 - req_ready,
            req_ready,
            1 if (resp_valid and not resp_ready) else 0,
            ev4,
            ev5_before,
            1 if (mem_req_valid and not mem_req_ready) else 0,
        ]
        ev5_after = 1 if ev4 else (0 if mem_resp_valid else ev5_before)
        self.ev5_state = ev5_after
        self.perf_history.append(
            {
                "seq": seq,
                "ev": ev,
                "ev4": ev4,
                "mem_resp": mem_resp_valid,
                "ev5_before": ev5_before,
                "ev5_after": ev5_after,
                "flush": flush_edge,
                "reset": reset_edge,
            }
        )

        # ---- reset / flush cancellation ---------------------------------
        if reset_asserted:
            state_before = self.state
            self._emit_control(cancel_kind="reset", cancel_state=state_before)
            self._sample_cancel_shape(pre, out)
            if out("io_refill_level") == 3:
                self._emit_control(fill_observe="level_initial3_after_reset")
            self.cancelled_recently = True
            self.pending_cancel_shape = False
            self.ctx = None
            self.state = "idle"
            self.wait_run = {ch: 0 for ch in self.wait_run}
            self.prev_bm_req = None
            self.prev_ll = None
            self.prev_resp = None
            self.flush_seen_in_inflight = False
        elif flush_edge:
            state_before = self.state
            if len(flush_pins) >= 2:
                kind = "combined_flush"
            else:
                kind = {
                    "io_sfence_valid": "sfence_valid",
                    "io_csr_satp_changed": "satp_changed",
                    "io_csr_vsatp_changed": "vsatp_changed",
                    "io_csr_hgatp_changed": "hgatp_changed",
                    "io_csr_priv_virtChanged": "priv_virt_changed",
                }[flush_pins[0]]
            self._emit_control(cancel_kind=kind, cancel_state=state_before)
            if ev5_before == 1 or ev5_after == 1:
                self.flush_seen_in_inflight = True
            self.cancelled_recently = True
            self.pending_cancel_shape = True
            self.ctx = None
            self.state = "idle"
            self.wait_run = {ch: 0 for ch in self.wait_run}
            self.prev_bm_req = None
            self.prev_ll = None
            self.prev_resp = None
        elif self.pending_cancel_shape:
            self._sample_cancel_shape(pre, out)
            self.pending_cancel_shape = False

        if not reset_edge and not flush_edge and self.ctx is not None:
            if (
                ctrl.get("io_csr_mPBMTE", 0) != self.prev_mpbmte
                or ctrl.get("io_csr_hPBMTE", 0) != self.prev_hpbmte
                or ctrl.get("io_csr_mbmc_BME", 0) != self.prev_bme
                or ctrl.get("io_csr_mbmc_CMODE", 0) != self.prev_cmode
            ):
                self._emit_control(cancel_kind="non_cancel_pbmte_bitmap_change")

        # ---- accept+1 evaluation ----------------------------------------
        if (
            self.ctx is not None
            and not reset_edge
            and not flush_edge
            and not self.ctx["post_accept_done"]
            and seq == self.ctx["accept_seq"] + 1
        ):
            self._evaluate_post_accept(pre, out, ctrl)
            self.ctx["post_accept_done"] = True

        # ---- busy reject ------------------------------------------------
        if self.ctx is not None and req_valid and not req_ready:
            self._emit_accept(req_accept_kind="busy_reject")

        # ---- accept -----------------------------------------------------
        if new_accepts and not reset_edge:
            self._handle_accept(new_accepts[0], pre, out, driven, ctrl, seq)

        # ---- target requests / responses --------------------------------
        if self.ctx is not None and not reset_edge and not flush_edge:
            mem_was_waiting = self.ctx["mem_waiting_for_resp"]
            h_was_waiting = self.ctx["h_waiting_for_resp"]
            if new_mem_reqs:
                self._handle_mem_request(new_mem_reqs[0], pre, out, driven, ctrl, seq)
            if new_h_reqs:
                self._handle_h_request(new_h_reqs[0], pre, out, driven, ctrl, seq)
            if new_bm_reqs:
                self._handle_bm_request(new_bm_reqs[0], pre, out, driven, ctrl, seq)

            if mem_resp_valid:
                if mem_was_waiting:
                    self._handle_mem_response(pre, out, driven, ctrl, seq)
                elif new_mem_reqs:
                    self._emit_walk(target_return="same_cycle_return_ignored")
                else:
                    self._emit_walk(target_return="early_return_before_request_ignored")
            if h_resp_valid:
                if h_was_waiting:
                    self._handle_h_response(pre, out, driven, ctrl, seq)
                elif new_h_reqs:
                    self._emit_walk(target_return="same_cycle_return_ignored")
                else:
                    self._emit_walk(target_return="early_return_before_request_ignored")

            if bm_resp_valid and bm_resp_ready:
                self._handle_bm_response(driven, seq)

        # ---- deliveries -------------------------------------------------
        if new_resps and not reset_edge:
            self._handle_resp_delivery(new_resps[0], pre, out, driven, ctrl, seq)
        if new_lls and not reset_edge:
            self._handle_ll_delivery(new_lls[0], pre, out, driven, ctrl, seq)

        # ---- post-delivery readiness ------------------------------------
        if self.prev_delivery is not None and self.prev_delivery[1] == seq - 1:
            if out("io_req_ready") == 1:
                if self.prev_delivery[0] == "resp":
                    self._emit_result(resp_completion="resp_post_consume_ready")
                else:
                    self._emit_result(ll_handoff="ll_post_handshake_ready")

        if (new_resps or new_lls) and not new_accepts and out("io_req_ready") == 0:
            self._emit_accept(req_accept_kind="consume_cycle_no_accept")

        # ---- wait / backpressure / mask ---------------------------------
        self._sample_waits(pre, out, driven)
        if self.ctx is not None:
            self._sample_mask(pre, out, driven)

        # ---- perf sampling ----------------------------------------------
        self._sample_perf(out, seq, reset_edge)

        # ---- trailing state ---------------------------------------------
        self.prev_reset = 1 if reset_edge else 0
        self.prev_mpbmte = ctrl.get("io_csr_mPBMTE", 0)
        self.prev_hpbmte = ctrl.get("io_csr_hPBMTE", 0)
        self.prev_bme = ctrl.get("io_csr_mbmc_BME", 0)
        self.prev_cmode = ctrl.get("io_csr_mbmc_CMODE", 0)
        self.prev_bm_req = (
            {
                "bmppn": out("io_bitmap_req_bits_bmppn"),
                "vpn": out("io_bitmap_req_bits_vpn"),
                "level": out("io_bitmap_req_bits_level"),
                "s2xlate": out("io_bitmap_req_bits_s2xlate"),
                "n": out("io_bitmap_req_bits_n"),
            }
            if bm_req_valid
            else None
        )
        self.prev_ll = (
            {
                "vpn": out("io_llptw_bits_req_info_vpn"),
                "s2xlate": out("io_llptw_bits_req_info_s2xlate"),
                "source": out("io_llptw_bits_req_info_source"),
            }
            if ll_valid
            else None
        )
        self.prev_resp = self._resp_payload(pre) if resp_valid else None
        if not reset_edge and not flush_edge:
            self.state = self._classify_state(pre, out, driven)

    # -- helpers ----------------------------------------------------------
    def _sample_cancel_shape(self, pre, out):
        if out("io_req_ready") == 1:
            self._emit_control(cancel_shape="req_ready_high")
        if out("io_resp_valid") == 0:
            self._emit_control(cancel_shape="resp_valid_low")
        if out("io_llptw_valid") == 0:
            self._emit_control(cancel_shape="ll_valid_low")
        if out("io_mem_req_valid") == 0:
            self._emit_control(cancel_shape="mem_req_valid_low")
        if out("io_hptw_req_valid") == 0:
            self._emit_control(cancel_shape="h_req_valid_low")
        if out("io_bitmap_req_valid") == 0:
            self._emit_control(cancel_shape="bm_req_valid_low")
        if out("io_bitmap_resp_ready") == 0:
            self._emit_control(cancel_shape="bm_resp_ready_low")
        if out("io_resp_valid") == 0 and out("io_llptw_valid") == 0:
            self._emit_control(cancel_shape="no_error_response_generated")
        if (
            out("io_mem_req_valid") == 0
            and out("io_hptw_req_valid") == 0
            and out("io_bitmap_req_valid") == 0
            and out("io_llptw_valid") == 0
        ):
            self._emit_control(cancel_shape="no_auto_replay")

    def _classify_state(self, pre, out, driven):
        if self.ctx is None:
            return "idle"
        if out("io_resp_valid") and not driven["resp"].get("io_resp_ready", 0):
            return "resp_backpressure"
        if out("io_llptw_valid") and not driven["ll"].get("io_llptw_ready", 0):
            return "ll_waiting"
        if out("io_mem_req_valid") and not driven["mem"].get("io_mem_req_ready", 0):
            return "waiting_mem"
        if out("io_hptw_req_valid") and not driven["h"].get("io_hptw_req_ready", 0):
            return "waiting_h"
        if out("io_bitmap_req_valid") and not driven["bitmap"].get("io_bitmap_req_ready", 0):
            return "waiting_bm"
        if self.ctx.get("mem_waiting_for_resp"):
            return "waiting_mem"
        if self.ctx.get("h_waiting_for_resp"):
            return "waiting_h"
        if self.ctx.get("bm_waiting_for_resp"):
            return "waiting_bm"
        return "checking_pmp"

    def _resp_payload(self, pre):
        parts = [
            pre["io_resp_bits_source"].as_int(),
            pre["io_resp_bits_s2xlate"].as_int(),
            pre["io_resp_bits_resp_not_super"].as_int(),
            pre["io_resp_bits_h_resp_gpf"].as_int(),
            pre["io_resp_bits_h_resp_gaf"].as_int(),
        ]
        for slot in range(8):
            for field in (
                "tag", "asid", "vmid", "n", "pbmt",
                "perm_d", "perm_a", "perm_g", "perm_u", "perm_x", "perm_w", "perm_r",
                "level", "v", "ppn", "ppn_low", "af", "pf", "cf",
            ):
                parts.append(pre[f"io_resp_bits_resp_entry_{slot}_{field}"].as_int())
        for slot in range(8):
            parts.append(pre[f"io_resp_bits_resp_pteidx_{slot}"].as_int())
        for name in (
            "tag", "vmid", "n", "pbmt", "ppn",
            "perm_d", "perm_a", "perm_x", "perm_w", "perm_r", "level",
        ):
            parts.append(pre[f"io_resp_bits_h_resp_entry_{name}"].as_int())
        return tuple(parts)

    def _h_fields(self, driven):
        return {key: driven["h"].get(pin, 0) for key, pin in H_RESP_FIELD_MAP.items()}

    def _handle_accept(self, accept, pre, out, driven, ctrl, seq):
        req = accept.request
        if self.ctx is not None:
            return
        selected_root = (
            ctrl.get("io_csr_vsatp_ppn", 0) if req.s2xlate != 0 else ctrl.get("io_csr_satp_ppn", 0)
        ) & MASK44
        selected_mode = (
            ctrl.get("io_csr_vsatp_mode", 0) if req.s2xlate != 0 else ctrl.get("io_csr_satp_mode", 0)
        )
        self.ctx = {
            "request": req,
            "accept_seq": seq,
            "accept_edge": accept.accept_edge,
            "csr_accept": {k: v for k, v in ctrl.items()},
            "selected_root": selected_root,
            "selected_mode": selected_mode,
            "refill_vpn_at_accept": out("io_refill_req_info_vpn"),
            "post_accept_done": False,
            "h_request_count": 0,
            "h_waiting_for_resp": False,
            "h_last_req_seq": None,
            "h_responses": [],
            "final_h_seen": False,
            "final_h_fields": None,
            "final_gpf_seen": False,
            "final_gaf_seen": False,
            "inter_no_read": False,
            "mem_request_count": 0,
            "mem_waiting_for_resp": False,
            "mem_last_req_seq": None,
            "mem_resp_seq": None,
            "bm_request_count": 0,
            "bm_waiting_for_resp": False,
            "bm_req_handshake_done": False,
            "bm_resp_cf": None,
            "bm_resp_seen": False,
            "bm_ready_sampled": False,
            "ptes": [],
            "pte_valid_seen": False,
            "resp_count": 0,
            "ll_count": 0,
            "last_read_level": None,
            "last_pte_level": None,
            "mask_high_seen": False,
            "mask_prev_high": False,
            "pmp_ld_seen": False,
            "pmp_mmio_seen": False,
            "wait_seen": False,
            "mpbmte_changed": False,
            "hpbmte_changed": False,
            "bme_changed": False,
            "cmode_changed": False,
            "walk_mode_sampled": False,
        }

        self._emit_accept(req_accept_kind="idle_accept")
        target_ready_zero = (
            driven["mem"].get("io_mem_req_ready", 0) == 0
            and driven["h"].get("io_hptw_req_ready", 0) == 0
            and driven["bitmap"].get("io_bitmap_req_ready", 0) == 0
            and driven["ll"].get("io_llptw_ready", 0) == 0
            and driven["resp"].get("io_resp_ready", 0) == 0
        )
        if target_ready_zero:
            self._emit_accept(req_accept_kind="idle_target_bp_accept")
        if self.prev_delivery is not None and self.prev_delivery[1] == seq - 1:
            if self.prev_delivery[0] == "resp":
                self._emit_accept(req_accept_kind="post_resp_next_cycle_accept")
            else:
                self._emit_accept(req_accept_kind="post_ll_next_cycle_accept")
        if self.cancelled_recently:
            self._emit_control(cancel_shape="post_cancel_new_request_accept")
            self.cancelled_recently = False

        self._emit_accept(req_s2xlate_mode=req.s2xlate)

        if req.l3_hit == 1 and selected_mode != 9:
            self._emit_accept(mode_gate="l3hit_ignored_non_mode9")
        if req.l3_hit == 1 and selected_mode == 9:
            self._emit_accept(mode_gate="l3hit_used_mode9")
        if req.jmp_bitmap_check == 1 and req.s2xlate == 2:
            self._emit_accept(mode_gate="jump_blocked_mode2")
        if req.jmp_bitmap_check == 1 and req.s2xlate != 2:
            self._emit_accept(mode_gate="jump_allowed_non_mode2")

        if req.stage1_hit == 1:
            bits = [
                i
                for i in range(8)
                if driven["req"].get(f"io_req_bits_stage1_pteidx_{i}", 0)
            ]
            if len(bits) == 1:
                self._emit_accept(stage1_slot=bits[0])

        if req.jmp_bitmap_check == 1 and req.stage1_hit == 1 and req.s2xlate != 2:
            self._emit_accept(jump_stage1_diagnostic="observed_jump_with_stage1hit")

        if req.jmp_bitmap_check == 1 and req.s2xlate != 2:
            self.ctx["pte_valid_seen"] = True
            pbmte = (
                ctrl.get("io_csr_hPBMTE", 0)
                if req.s2xlate != 0
                else ctrl.get("io_csr_mPBMTE", 0)
            )
            self._record_pte(self.ctx, req.bitmap_pte, req.sp_level, pbmte, "jump")

    def _evaluate_post_accept(self, pre, out, ctrl):
        ctx = self.ctx
        req = ctx["request"]
        obs_level = out("io_refill_level")
        obs_vpn = out("io_refill_req_info_vpn")
        obs_s2 = out("io_refill_req_info_s2xlate")
        obs_src = out("io_refill_req_info_source")
        jump_allowed = req.jmp_bitmap_check == 1 and req.s2xlate != 2

        if obs_s2 == req.s2xlate:
            self._emit_control(fill_observe="fill_s2xlate")
        if obs_src == req.source:
            self._emit_control(fill_observe="fill_source")

        if jump_allowed:
            if obs_level == req.sp_level:
                self._emit_accept(init_jump="jump_sp_level")
                self._emit_control(fill_observe="level_jump_sp_level")
            if obs_vpn == req.vpn:
                self._emit_accept(stage1_reuse="jump_updates_vpn")
                self._emit_control(fill_observe="fill_vpn_normal")
        elif req.stage1_hit == 1:
            if obs_vpn == ctx["refill_vpn_at_accept"] and req.vpn != ctx["refill_vpn_at_accept"]:
                self._emit_accept(stage1_reuse="pure_stage1_vpn_unchanged")
                self._emit_control(fill_observe="fill_vpn_stage1_unchanged")
        else:
            if obs_vpn == req.vpn:
                self._emit_accept(stage1_reuse="normal_updates_vpn")
                self._emit_control(fill_observe="fill_vpn_normal")
            if req.s2xlate in (0, 1, 3):
                if req.l2_hit == 1 and obs_level == 1:
                    self._emit_accept(init_root_level="start_level1_l2hit")
                elif (
                    req.l2_hit == 0
                    and ctx["selected_mode"] == 9
                    and req.l3_hit == 1
                    and obs_level == 2
                ):
                    self._emit_accept(init_root_level="start_level2_l3hit_mode9")
                elif req.l2_hit == 0 and ctx["selected_mode"] != 9 and obs_level == 2:
                    self._emit_accept(init_root_level="start_level2_default")
                elif (
                    req.l2_hit == 0
                    and ctx["selected_mode"] == 9
                    and req.l3_hit == 0
                    and obs_level == 3
                ):
                    self._emit_accept(init_root_level="start_level3_miss")

    def _record_pte(self, ctx, pte, level, pbmte, source):
        f = _pte_bits(pte)
        full_gvpn = ((f["ppn_high"] << 36) | f["ppn"]) & MASK44
        hgatp_mode = ctx["csr_accept"].get("io_csr_hgatp_mode", 0)
        overflow = bool(
            (hgatp_mode == 8 and (full_gvpn >> 29) != 0)
            or (hgatp_mode == 9 and (full_gvpn >> 38) != 0)
        )
        ctx["ptes"].append(
            {
                "pte": pte,
                "level": level,
                "pbmte": pbmte,
                "source": source,
                "clean_leaf": _is_clean_leaf(pte, level, pbmte),
                "clean_nonleaf": _is_clean_nonleaf(pte, level, pbmte),
                "reasons": _pte_fault_reasons(pte, level, pbmte),
                "overflow_pte": overflow,
                "fault": _pte_fault(pte, level, pbmte),
            }
        )
        ctx["last_pte_level"] = level

    def _sample_first_target(self, req, s2xlate):
        ctx = self.ctx
        if req.jmp_bitmap_check == 1 or req.stage1_hit == 1:
            return
        if not ctx["walk_mode_sampled"]:
            ctx["walk_mode_sampled"] = True
            self._emit_walk(walk_mode=f"mode{s2xlate}")

    def _handle_mem_request(self, entry, pre, out, driven, ctrl, seq):
        ctx = self.ctx
        req = ctx["request"]
        addr = out("io_mem_req_bits_addr")
        pmp_addr = out("io_pmp_req_bits_addr")
        level = out("io_refill_level")
        count_before = ctx["mem_request_count"]
        ctx["mem_request_count"] += 1
        ctx["mem_waiting_for_resp"] = True
        ctx["mem_last_req_seq"] = seq

        self._sample_first_target(req, req.s2xlate)

        if pmp_addr == addr:
            self._emit_walk(walk_addr_path="pmp_addr_equals_mem_addr")
        if (
            driven["pmp"].get("io_pmp_resp_ld", 0) == 0
            and driven["pmp"].get("io_pmp_resp_mmio", 0) == 0
        ):
            self._emit_walk(walk_protect_mask="pmp_allow_mem_issued")
        if ctx["mask_high_seen"] and driven["mem"].get("io_mem_mask", 0) == 0:
            self._emit_walk(walk_protect_mask="mem_mask_clear_restores")
            self._emit_boundary(wait_mask="mask_deassert_restores")

        if ctx["last_read_level"] is not None and level == ctx["last_read_level"] - 1:
            self._emit_control(fill_observe="level_decrement_on_walk")
        ctx["last_read_level"] = level

        if (
            req.jmp_bitmap_check == 0
            and req.stage1_hit == 0
            and req.s2xlate in (0, 1)
            and level in (1, 2, 3)
        ):
            index = (addr >> 3) & 0x1FF
            shift = {1: 9, 2: 18, 3: 27}[level]
            exp_index = (req.vpn >> shift) & 0x1FF
            if index == exp_index:
                self._emit_walk(
                    walk_addr_path={
                        1: "level1_vpn_17_9",
                        2: "level2_vpn_26_18",
                        3: "level3_vpn_35_27",
                    }[level]
                )
            if count_before == 0 and index == exp_index:
                page = (addr >> 12) & MASK36
                root_page = ctx["selected_root"] & MASK36
                req_page = req.ppn & MASK36
                if req.l2_hit == 1 or (ctx["selected_mode"] == 9 and req.l3_hit == 1):
                    if page == req_page:
                        self._emit_accept(init_root_level="req_ppn_on_l2hit")
                else:
                    if page == root_page:
                        self._emit_accept(init_root_level="csr_ppn_default")
                        self._emit_accept(
                            init_root_level="vsatp_root" if req.s2xlate != 0 else "satp_root"
                        )

        if (
            req.jmp_bitmap_check == 0
            and req.stage1_hit == 0
            and req.s2xlate in (0, 1, 3)
            and level in (1, 2, 3)
        ):
            self._emit_walk(walk_mode=f"mode{req.s2xlate}", walk_level=f"level{level}")

        if req.jmp_bitmap_check == 0 and req.stage1_hit == 0 and ctx["mem_request_count"] == 1:
            self._emit_accept(init_jump="nonjump_normal")

    def _handle_h_request(self, entry, pre, out, driven, ctrl, seq):
        ctx = self.ctx
        req = ctx["request"]
        gvpn = out("io_hptw_req_bits_gvpn")
        count_before = ctx["h_request_count"]
        ctx["h_request_count"] += 1
        ctx["h_waiting_for_resp"] = True
        ctx["h_last_req_seq"] = seq

        self._sample_first_target(req, req.s2xlate)

        if req.stage1_hit == 1:
            self._emit_walk(walk_addr_path="h_final_stage1")
            slot = req.pteidx_slot
            entry_obj = req.entries[slot]
            level = entry_obj.level
            n = entry_obj.n
            if level == 0:
                self._emit_accept(
                    stage1_reuse="rebuilt_level0_n" if n else "rebuilt_level0"
                )
            elif level == 1:
                self._emit_accept(stage1_reuse="rebuilt_level1")
            elif level == 2:
                self._emit_accept(stage1_reuse="rebuilt_level2")
            elif level == 3:
                self._emit_accept(stage1_reuse="rebuilt_level3")
        elif req.s2xlate == 2:
            self._emit_walk(walk_addr_path="h_final_mode2")
            if req.l2_hit == 0 and req.l3_hit == 0 and gvpn == req.vpn:
                self._emit_accept(init_root_level="mode2_gpa_zero_extend_vpn")
        elif req.s2xlate == 3:
            if count_before == 0:
                self._emit_walk(walk_addr_path="h_for_walk_addr_mode3")
                if gvpn == (ctx["selected_root"] & MASK44):
                    self._emit_accept(init_root_level="vsatp_root")
                    self._emit_accept(init_root_level="csr_ppn_default")

    def _handle_bm_request(self, entry, pre, out, driven, ctrl, seq):
        ctx = self.ctx
        req = ctx["request"]
        ctx["bm_request_count"] += 1
        ctx["bm_waiting_for_resp"] = True
        ctx["bm_req_handshake_done"] = True

        self._sample_first_target(req, req.s2xlate)
        self._emit_walk(bitmap_check="bm_triggered")

        if ctx["ptes"]:
            last = ctx["ptes"][-1]
            f = _pte_bits(last["pte"])
            if (
                out("io_bitmap_req_bits_bmppn") == f["ppn"]
                and out("io_bitmap_req_bits_vpn") == req.vpn
                and out("io_bitmap_req_bits_level") == last["level"]
                and out("io_bitmap_req_bits_s2xlate") == req.s2xlate
                and out("io_bitmap_req_bits_n") == f["n"]
            ):
                self._emit_walk(bitmap_check="bm_request_fields")

        bitmap_enable = ctrl.get("io_csr_mbmc_BME", 0) & (
            1 - ctrl.get("io_csr_mbmc_CMODE", 0)
        )
        if req.s2xlate in (0, 1) and req.jmp_bitmap_check == 0 and bitmap_enable:
            self._emit_accept(mode_gate="ordinary_bitmap_path_mode01")

    def _handle_mem_response(self, pre, out, driven, ctrl, seq):
        ctx = self.ctx
        req = ctx["request"]
        self._emit_walk(target_return="mem_return_accepted")
        if ctx["mem_last_req_seq"] is not None and seq - ctx["mem_last_req_seq"] >= 2:
            self._emit_walk(target_return="late_return_after_wait")
        ctx["mem_waiting_for_resp"] = False
        ctx["mem_resp_seq"] = seq
        ctx["pte_valid_seen"] = True
        pte = driven["mem"]["io_mem_resp_bits"]
        level = out("io_refill_level")
        pbmte = (
            ctrl.get("io_csr_hPBMTE", 0)
            if req.s2xlate != 0
            else ctrl.get("io_csr_mPBMTE", 0)
        )
        self._record_pte(ctx, pte, level, pbmte, "mem")

    def _handle_h_response(self, pre, out, driven, ctrl, seq):
        ctx = self.ctx
        req = ctx["request"]
        self._emit_walk(target_return="h_return_accepted")
        if ctx["h_last_req_seq"] is not None and seq - ctx["h_last_req_seq"] >= 2:
            self._emit_walk(target_return="late_return_after_wait")
        ctx["h_waiting_for_resp"] = False
        fields = self._h_fields(driven)
        intermediate = (
            req.s2xlate == 3 and req.stage1_hit == 0 and ctx["h_request_count"] == 1
        )
        if intermediate:
            ctx["h_responses"].append(("intermediate", fields))
            level = fields["level"]
            n = fields["n"]
            if level == 0:
                self._emit_walk(
                    h_merge="intermediate_level0_n1" if n else "intermediate_level0_n0"
                )
            elif level == 1:
                self._emit_walk(h_merge="intermediate_level1")
            elif level == 2:
                self._emit_walk(h_merge="intermediate_level2")
            elif level == 3:
                self._emit_walk(h_merge="intermediate_level3")
            if fields["perm_r"] == 0 and fields["gaf"] == 0:
                ctx["inter_no_read"] = True
        else:
            ctx["final_h_seen"] = True
            ctx["final_h_fields"] = fields
            ctx["h_responses"].append(("final", fields))
            if fields["gpf"] == 1:
                ctx["final_gpf_seen"] = True
            if fields["gaf"] == 1:
                ctx["final_gaf_seen"] = True

    def _handle_bm_response(self, driven, seq):
        ctx = self.ctx
        if ctx is None:
            return
        cf = driven["bitmap"].get("io_bitmap_resp_bits_cf", 0)
        ctx["bm_resp_cf"] = cf
        ctx["bm_resp_seen"] = True
        ctx["bm_waiting_for_resp"] = False

    def _guest_overflow_info(self, ctx):
        req = ctx["request"]
        csr = ctx["csr_accept"]
        hgatp_mode = csr.get("io_csr_hgatp_mode", 0)
        root = (
            csr.get("io_csr_vsatp_ppn", 0) if req.s2xlate != 0 else csr.get("io_csr_satp_ppn", 0)
        ) & MASK44
        selected_mode = (
            csr.get("io_csr_vsatp_mode", 0) if req.s2xlate != 0 else csr.get("io_csr_satp_mode", 0)
        )
        if req.stage1_hit == 1:
            slot = req.pteidx_slot
            entry = req.entries[slot]
            gppn = _stage1_guest_ppn(entry, slot)
            if hgatp_mode == 8 and (gppn >> 29) != 0:
                return ("mode8", gppn)
            if hgatp_mode == 9 and (gppn >> 38) != 0:
                return ("mode9", gppn)
            return None
        if req.s2xlate == 2:
            if hgatp_mode == 8 and ((req.vpn >> 29) & 0x1FF) != 0:
                return ("mode8", req.vpn & MASK38)
            return None
        if req.s2xlate == 3:
            gvpn_wire = (
                req.ppn if (req.l2_hit or (selected_mode == 9 and req.l3_hit)) else root
            ) & MASK44
            if hgatp_mode == 8 and (gvpn_wire >> 29) != 0:
                return ("mode8", gvpn_wire)
            if hgatp_mode == 9 and (gvpn_wire >> 38) != 0:
                return ("mode9", gvpn_wire)
        return None

    def _is_reuse(self, req, resp):
        for slot, entry in enumerate(req.entries):
            resp_entry = resp.entries[slot]
            for field in ENTRY_COMPARE_FIELDS:
                if resp_entry[field] != getattr(entry, field):
                    return False
        if resp.pteidx != ((1 << req.pteidx_slot) & 0xFF):
            return False
        if resp.not_super != (req.not_super & 1):
            return False
        return True

    def _handle_resp_delivery(self, entry, pre, out, driven, ctrl, seq):
        resp = entry["response"]
        ctx = self.ctx
        if ctx is None:
            return
        req = ctx["request"]
        ctx["resp_count"] += 1

        e0 = resp.entries[0]
        pf, af, cf = e0["pf"], e0["af"], e0["cf"]
        gpf, gaf = resp.gpf, resp.gaf
        rlevel = e0["level"]
        bitmap_enable = ctrl.get("io_csr_mbmc_BME", 0) & (
            1 - ctrl.get("io_csr_mbmc_CMODE", 0)
        )
        overflow_info = self._guest_overflow_info(ctx)
        any_clean_leaf = any(p["clean_leaf"] for p in ctx["ptes"])
        any_clean_nonleaf = any(p["clean_nonleaf"] for p in ctx["ptes"])

        # result mode x terminal
        self._emit_result(
            result_mode=f"mode{resp.s2xlate}", result_terminal="resp_complete"
        )
        if req.s2xlate == 1 and ctx["h_request_count"] == 0:
            self._emit_accept(mode_gate="h_not_requested_mode1")
        if req.s2xlate in (2, 3) and ctx["h_request_count"] > 0:
            self._emit_accept(mode_gate="h_requested_mode23")
        if req.jmp_bitmap_check == 1 and req.s2xlate != 2 and ctx["mem_request_count"] == 0:
            self._emit_accept(init_jump="jump_cached_pte")
        if req.stage1_hit == 1:
            pteidx = resp.pteidx & 0xFF
            if pteidx and (pteidx & (pteidx - 1)) == 0:
                slot = pteidx.bit_length() - 1
                selected_entry = resp.entries[slot]
            else:
                selected_entry = e0
            self._emit_accept(
                stage1_level=selected_entry["level"],
                stage1_n=selected_entry["n"],
            )
        if ctx["inter_no_read"] and gpf == 1 and gaf == 0:
            self._emit_walk(h_merge="intermediate_no_read_gpf")
        if ctx["final_h_seen"]:
            if gpf == 0 and gaf == 0:
                self._emit_walk(h_merge="final_ok")
            if ctx["final_gpf_seen"] and gpf == 1:
                self._emit_walk(h_merge="final_gpf")
            if ctx["final_gaf_seen"] and gaf == 1:
                self._emit_walk(h_merge="final_gaf")
            if len(ctx["h_responses"]) >= 2:
                first = ctx["h_responses"][0][1]
                last = ctx["h_responses"][-1][1]
                if (
                    (first["tag"], first["vmid"], first["ppn"], first["level"])
                    != (last["tag"], last["vmid"], last["ppn"], last["level"])
                    and all(
                        resp.h_resp.get(k) == last[k]
                        for k in ("tag", "vmid", "ppn", "level")
                    )
                ):
                    self._emit_walk(h_merge="override_previous_h")
        if ctx["last_pte_level"] in (2, 3) or (not ctx["ptes"] and rlevel in (2, 3)):
            self._emit_result(ll_handoff="non_ll_level2_or_3")
        if pf or af or gpf or gaf:
            self._emit_result(ll_handoff="non_ll_contains_fault")

        if req.stage1_hit == 1 and ctx["final_h_seen"] and gpf == 0:
            self._emit_result(resp_completion="stage1_h_final_resp")
        if (
            req.stage1_hit == 1
            and overflow_info is not None
            and gpf == 1
            and ctx["h_request_count"] == 0
        ):
            self._emit_result(resp_completion="stage1_gpa_oob_resp")
        if (
            req.stage1_hit == 0
            and pf == 0
            and af == 0
            and gpf == 0
            and gaf == 0
            and any_clean_leaf
        ):
            self._emit_result(resp_completion="nonhit_leaf_resp")
        if req.stage1_hit == 0 and (pf or af or gpf or gaf):
            self._emit_result(resp_completion="nonhit_fault_resp")
        if ctx["resp_count"] == 1:
            self._emit_result(resp_completion="resp_consume_once")
        if bitmap_enable and ctx["bm_request_count"] > 0 and ctx["bm_resp_seen"]:
            self._emit_result(resp_completion="resp_delayed_by_bitmap")
        if ctx["final_h_seen"]:
            self._emit_result(resp_completion="resp_delayed_by_h")
        if ctx["wait_seen"]:
            self._emit_boundary(wait_safety="single_delivery_after_resume")

        # PTE parse / fault classification
        if any_clean_leaf and pf == 0:
            self._emit_walk(pte_parse_fault="leaf_valid")
        if any_clean_nonleaf:
            self._emit_walk(pte_parse_fault="nonleaf_valid")
        if pf == 1:
            for p in ctx["ptes"]:
                r = p["reasons"]
                if r["reserved"]:
                    self._emit_walk(pte_parse_fault="pf_reserved_nonzero")
                if r["pbmt3"]:
                    self._emit_walk(pte_parse_fault="pf_pbmt_3")
                if r["pbmt_disabled"]:
                    self._emit_walk(pte_parse_fault="pf_pbmt_disabled_nonzero")
                if r["v0"]:
                    self._emit_walk(pte_parse_fault="pf_v0")
                if r["write_only"]:
                    self._emit_walk(pte_parse_fault="pf_write_only")
                if r["nonleaf_u_a_d_n"]:
                    self._emit_walk(pte_parse_fault="pf_nonleaf_u_a_d_n")
                if r["nonleaf_pbmt"]:
                    self._emit_walk(pte_parse_fault="pf_nonleaf_pbmt_nonzero")
                if r["leaf_align1"]:
                    self._emit_walk(pte_parse_fault="pf_leaf_align_level1")
                if r["leaf_align2"]:
                    self._emit_walk(pte_parse_fault="pf_leaf_align_level2")
                if r["leaf_align3"]:
                    self._emit_walk(pte_parse_fault="pf_leaf_align_level3")
                if r["n_not_level0"]:
                    self._emit_walk(pte_parse_fault="pf_n_not_level0")
                if r["n_low4_not_8"]:
                    self._emit_walk(pte_parse_fault="pf_n_low4_not_8")
            if af == 0 and any(
                _pte_bits(p["pte"])["ppn_high"] != 0
                and _pte_bits(p["pte"])["v"] == 1
                and any(p["reasons"].values())
                for p in ctx["ptes"]
            ):
                self._emit_walk(pte_parse_fault="pf_suppresses_af")
        if af == 1 and req.s2xlate in (0, 1):
            if any(
                _pte_bits(p["pte"])["ppn_high"] != 0 and _pte_bits(p["pte"])["v"] == 1
                for p in ctx["ptes"]
            ):
                self._emit_walk(pte_parse_fault="af_high_ppn_nonzero_mode01")
        if req.s2xlate == 0 and ctx["mpbmte_changed"]:
            if (
                any(
                    _pte_bits(p["pte"])["pbmt"] != 0 and p["pbmte"] == 1
                    for p in ctx["ptes"]
                )
                and pf == 0
            ):
                self._emit_walk(pte_parse_fault="pbmte_machine_mode0_live")
        if req.s2xlate in (2, 3):
            for p in ctx["ptes"]:
                if _pte_bits(p["pte"])["pbmt"] in (1, 2):
                    if (p["pbmte"] == 1 and pf == 0) or (p["pbmte"] == 0 and pf == 1):
                        self._emit_walk(pte_parse_fault="pbmte_virtual_mode23_live")
                        break
        if req.jmp_bitmap_check == 1 and req.s2xlate != 2 and ctx["mem_request_count"] == 0:
            self._emit_walk(pte_parse_fault="jump_snapshot_pte_used")

        # guest faults
        if gpf == 1 and overflow_info is not None:
            self._emit_walk(
                guest_fault=(
                    "gpf_mode8_ppn_overflow"
                    if overflow_info[0] == "mode8"
                    else "gpf_mode9_ppn_overflow"
                )
            )
        if gaf == 1:
            self._emit_walk(guest_fault="gaf_guest_access")
        if gpf == 1 and ctx["h_request_count"] == 0 and overflow_info is not None:
            self._emit_walk(guest_fault="first_addr_overflow_suppresses_h")
        if (
            (gpf == 1 or gaf == 1)
            and ctx["h_request_count"] > 0
            and any(p["overflow_pte"] for p in ctx["ptes"])
            and (ctx["final_gpf_seen"] or ctx["final_gaf_seen"] or ctx["inter_no_read"])
            and overflow_info is None
        ):
            self._emit_walk(guest_fault="existing_guest_fault_suppresses_later_check")
        if (
            (gpf == 1 or gaf == 1)
            and req.stage1_hit == 0
            and req.s2xlate == 2
            and overflow_info is not None
            and overflow_info[0] == "mode8"
            and ctx["h_request_count"] == 0
        ):
            self._emit_walk(guest_fault="existing_guest_fault_suppresses_later_check")
        if (
            pf == 1
            and gpf == 0
            and gaf == 0
            and any(p["fault"] == 1 and p["overflow_pte"] for p in ctx["ptes"])
        ):
            self._emit_walk(guest_fault="valid_pte_fault_suppresses_guest_check")

        # bitmap cf / disabled
        if ctx["bm_resp_seen"]:
            if ctx["bm_resp_cf"] == 0 and cf == 0:
                self._emit_walk(bitmap_check="bm_cf0")
            elif ctx["bm_resp_cf"] == 1 and cf == 1:
                self._emit_walk(bitmap_check="bm_cf1")
        if (
            req.s2xlate in (0, 1)
            and ctx["bm_request_count"] == 0
            and bitmap_enable == 0
            and pf == 0
            and any_clean_leaf
        ):
            self._emit_walk(bitmap_check="bm_not_triggered_disabled")
        if ctx["bme_changed"] or ctx["cmode_changed"]:
            self._emit_walk(bitmap_check="bme_cmode_live_control")

        # pmp reject AF
        if af == 1 and ctx["mem_request_count"] == 0 and ctx["pmp_ld_seen"]:
            self._emit_walk(walk_protect_mask="pmp_reject_ld_af")
        if af == 1 and ctx["mem_request_count"] == 0 and ctx["pmp_mmio_seen"]:
            self._emit_walk(walk_protect_mask="pmp_reject_mmio_af")

        # assemble path and fields
        is_reuse = self._is_reuse(req, resp)
        if is_reuse:
            if req.stage1_hit == 1:
                self._emit_result(assemble_path="reuse_stage1_hit")
                self._emit_accept(stage1_reuse="reuse_fields_preserved")
            if (
                req.stage1_hit == 0
                and (req.l2_hit or req.l3_hit)
                and (gpf or gaf)
                and not ctx["pte_valid_seen"]
            ):
                self._emit_result(assemble_path="reuse_hit_guest_fault_no_valid_pte")
            if all(e["af"] == 0 for e in resp.entries):
                self._emit_result(assemble_path="reuse_af_cleared")
            self._emit_result(assemble_path="reuse_fields_preserved")
        else:
            if (
                req.stage1_hit == 0
                and not ((req.l2_hit or req.l3_hit) and (gpf or gaf) and ctx["pte_valid_seen"])
                and pf == 0
                and af == 0
                and gpf == 0
                and gaf == 0
            ):
                self._emit_result(assemble_path="generate_normal")
            if (
                req.stage1_hit == 0
                and (req.l2_hit or req.l3_hit)
                and (gpf or gaf)
                and ctx["pte_valid_seen"]
            ):
                self._emit_result(assemble_path="generate_hit_guest_fault_with_valid_pte")
            if e0["tag"] == ((req.vpn >> 3) & ((1 << 35) - 1)):
                self._emit_result(assemble_fields="generate_tag_vpn_high")
            if resp.pteidx == (1 << (req.vpn & 7)):
                self._emit_result(assemble_fields="generate_pteidx_vpn_low3")
            if resp.not_super == 0:
                self._emit_result(assemble_fields="generate_not_super_zero")
            selected_asid = (
                ctrl.get("io_csr_vsatp_asid", 0)
                if req.s2xlate != 0
                else ctrl.get("io_csr_satp_asid", 0)
            )
            if e0["asid"] == (selected_asid & 0xFFFF):
                self._emit_result(assemble_fields="generate_asid_selected")
            hgatp_vmid = ctrl.get("io_csr_hgatp_vmid", 0)
            if (hgatp_vmid >> 14) != 0 and e0["vmid"] == (hgatp_vmid & 0x3FFF):
                self._emit_result(assemble_fields="generate_vmid_low14")

        if pf == 1:
            self._emit_result(assemble_fields="pf_set")
        if af == 1:
            self._emit_result(assemble_fields="af_set")
        if cf == 1:
            self._emit_result(assemble_fields="cf_set")
        if af == 0 and (pf == 1 or gpf == 1 or gaf == 1):
            self._emit_result(assemble_fields="af_suppressed_by_pf_or_guest")
        if af == 1 and not ctx["pte_valid_seen"]:
            self._emit_result(assemble_fields="level_from_af_protect")
        if (gpf == 1 or gaf == 1) and (
            req.s2xlate in (2, 3) or req.stage1_hit == 1
        ):
            self._emit_result(assemble_fields="level_from_guest")
        if af == 0 and gpf == 0 and gaf == 0:
            self._emit_result(assemble_fields="level_from_walk")

        if not ctx["pte_valid_seen"]:
            perms_zero = all(
                e0[k] == 0
                for k in (
                    "perm_d", "perm_a", "perm_g", "perm_u", "perm_x", "perm_w", "perm_r"
                )
            )
            if perms_zero and e0["ppn"] == ((ctx["selected_root"] >> 3) & ((1 << 41) - 1)):
                self._emit_result(assemble_fields="no_pte_perm_zero_ppn_fallback")

        if req.s2xlate == 2 and overflow_info is not None and gpf == 1:
            if resp.h_resp.get("tag") == (req.vpn & MASK38):
                self._emit_result(assemble_fields="h_oob_tag_gpaddr_49_12")
            cleared = (
                resp.h_resp.get("ppn") == 0
                and resp.h_resp.get("level") == 0
                and resp.h_resp.get("n") == 0
                and resp.h_resp.get("pbmt") == 0
                and resp.h_resp.get("perm_d") == 0
                and resp.h_resp.get("perm_a") == 0
                and resp.h_resp.get("perm_x") == 0
                and resp.h_resp.get("perm_w") == 0
                and resp.h_resp.get("perm_r") == 0
                and gaf == 0
            )
            if cleared:
                self._emit_result(assemble_fields="h_oob_clear_fields_gpf")

        if ctx["final_h_seen"] and overflow_info is None:
            ff = ctx["final_h_fields"]
            hresp = resp.h_resp
            if all(
                hresp.get(k) == ff[k]
                for k in (
                    "tag", "vmid", "n", "pbmt", "ppn",
                    "perm_d", "perm_a", "perm_x", "perm_w", "perm_r", "level",
                )
            ):
                if resp.gpf == ff["gpf"] and resp.gaf == ff["gaf"]:
                    self._emit_result(assemble_fields="h_keep_saved_fields")

        if (
            ctx["h_request_count"] == 0
            and pf == 0
            and af == 0
            and gpf == 0
            and gaf == 0
            and req.s2xlate in (0, 1)
            and req.stage1_hit == 0
        ):
            self._emit_result(assemble_fields="no_h_requirement_success")

        self.prev_delivery = ("resp", seq)
        self.ctx = None

    def _handle_ll_delivery(self, entry, pre, out, driven, ctrl, seq):
        transfer = entry["transfer"]
        ctx = self.ctx
        if ctx is None:
            return
        ctx["ll_count"] += 1
        self._emit_result(
            result_mode=f"mode{transfer.s2xlate}", result_terminal="ll_handoff"
        )
        level = out("io_refill_level")
        any_clean_nonleaf = any(p["clean_nonleaf"] for p in ctx["ptes"])
        if level == 1 and any_clean_nonleaf:
            self._emit_result(ll_handoff="ll_valid_level1_clean")
        self._emit_result(ll_handoff="ll_handshake_counted")
        if ctx["resp_count"] == 0:
            self._emit_result(ll_handoff="ll_no_resp_generated")
        bitmap_enable = ctrl.get("io_csr_mbmc_BME", 0) & (
            1 - ctrl.get("io_csr_mbmc_CMODE", 0)
        )
        if ctx["mem_resp_seq"] is not None:
            delay = seq - ctx["mem_resp_seq"]
            if bitmap_enable == 0 and delay == 1:
                self._emit_result(ll_handoff="ll_direct_without_bitmap")
            if bitmap_enable == 1 and delay == 2:
                self._emit_result(ll_handoff="ll_delayed_by_bitmap_check")
        if any_clean_nonleaf:
            self._emit_walk(pte_parse_fault="nonleaf_valid")
        if ctx["wait_seen"]:
            self._emit_boundary(wait_safety="single_delivery_after_resume")
        self.prev_delivery = ("ll", seq)
        self.ctx = None

    def _sample_waits(self, pre, out, driven):
        channels = {
            "req": (driven["req"].get("io_req_valid", 0), out("io_req_ready")),
            "mem": (out("io_mem_req_valid"), driven["mem"].get("io_mem_req_ready", 0)),
            "bm": (
                out("io_bitmap_req_valid"),
                driven["bitmap"].get("io_bitmap_req_ready", 0),
            ),
            "h": (out("io_hptw_req_valid"), driven["h"].get("io_hptw_req_ready", 0)),
            "ll": (out("io_llptw_valid"), driven["ll"].get("io_llptw_ready", 0)),
            "resp": (out("io_resp_valid"), driven["resp"].get("io_resp_ready", 0)),
        }
        for ch, (valid, ready) in channels.items():
            waiting = bool(valid and not ready)
            if waiting:
                self.wait_run[ch] += 1
                if self.wait_run[ch] == 1:
                    self._emit_boundary(wait_channel=ch)
                    self._emit_walk(target_return="wait_no_handshake_credit")
                    self._emit_boundary(wait_safety="no_handshake_credit_during_wait")
                    if self.ctx is not None and out("io_req_ready") == 0:
                        self._emit_boundary(
                            wait_safety="context_preserved_during_wait"
                        )
                        self.ctx["wait_seen"] = True
                elif self.wait_run[ch] == 2:
                    self._emit_boundary(wait_channel=ch, wait_length="multi_cycle")
            else:
                if self.wait_run[ch] == 1:
                    self._emit_boundary(wait_channel=ch, wait_length="single_cycle")
                self.wait_run[ch] = 0

        if out("io_llptw_valid") and not driven["ll"].get("io_llptw_ready", 0):
            cur = {
                "vpn": out("io_llptw_bits_req_info_vpn"),
                "s2xlate": out("io_llptw_bits_req_info_s2xlate"),
                "source": out("io_llptw_bits_req_info_source"),
            }
            if self.prev_ll is not None and self.prev_ll == cur:
                self._emit_result(ll_handoff="ll_backpressure_hold")
        if out("io_resp_valid") and not driven["resp"].get("io_resp_ready", 0):
            cur = self._resp_payload(pre)
            if self.prev_resp is not None and self.prev_resp == cur:
                self._emit_result(resp_completion="resp_backpressure_hold")
        if out("io_bitmap_req_valid") and not driven["bitmap"].get("io_bitmap_req_ready", 0):
            cur = {
                "bmppn": out("io_bitmap_req_bits_bmppn"),
                "vpn": out("io_bitmap_req_bits_vpn"),
                "level": out("io_bitmap_req_bits_level"),
                "s2xlate": out("io_bitmap_req_bits_s2xlate"),
                "n": out("io_bitmap_req_bits_n"),
            }
            if self.prev_bm_req is not None and self.prev_bm_req == cur:
                self._emit_walk(bitmap_check="bm_backpressure_hold")
        if (
            self.ctx is not None
            and self.ctx.get("bm_req_handshake_done")
            and out("io_bitmap_resp_ready") == 1
            and not self.ctx.get("bm_ready_sampled")
        ):
            self._emit_walk(bitmap_check="bm_handshake_then_resp_ready")
            self.ctx["bm_ready_sampled"] = True
        if (
            self.ctx is None
            and out("io_resp_valid") == 0
            and out("io_req_ready") == 1
        ):
            self._emit_result(resp_completion="resp_idle_zero")

    def _sample_mask(self, pre, out, driven):
        ctx = self.ctx
        mask = driven["mem"].get("io_mem_mask", 0)
        if mask == 1 and out("io_mem_req_valid") == 0:
            self._emit_walk(walk_protect_mask="mem_mask_suppresses_valid")
            self._emit_boundary(wait_mask="mask_assert_suppresses")
            if ctx.get("mask_prev_high"):
                self._emit_boundary(wait_mask="mask_remains_high")
            ctx["mask_high_seen"] = True
            ctx["mask_prev_high"] = True
        else:
            ctx["mask_prev_high"] = False

    def _sample_perf(self, out, seq, reset_edge):
        obs = [out(f"io_perf_{i}_value") for i in range(7)]
        if reset_edge or len(self.perf_history) < 3:
            return
        prev_ev = [int(v) for v in self.perf_history[-3]["ev"]]
        if obs == prev_ev:
            self._emit_control(perf_edge="two_cycle_delay_alignment")
        if all(v in (0, 1) for v in obs):
            self._emit_control(perf_edge="zero_extended_6bit")
        for j, name in PERF_EVENT_BINS.items():
            if obs[j] == 1 and prev_ev[j] == 1:
                self._emit_control(perf_events=name)
        if len(self.perf_history) >= 4:
            h3 = self.perf_history[-4]
            if obs[5] == 1 and h3["ev"][4] == 1 and h3["mem_resp"] == 0:
                self._emit_control(perf_edge="inflight_record_set_on_accept")
            if obs[5] == 1 and h3["ev"][4] == 1 and h3["mem_resp"] == 1:
                self._emit_control(perf_edge="inflight_priority_over_same_cycle_return")
            if (
                obs[5] == 0
                and h3["mem_resp"] == 1
                and h3["ev"][4] == 0
                and h3["ev5_before"] == 1
            ):
                self._emit_control(perf_edge="inflight_clear_on_return_no_accept")
            if h3["flush"] and h3["ev5_after"] == 1 and obs[5] == 1:
                self._emit_control(perf_edge="flush_does_not_clear_inflight")
        if (
            self.perf_history[-3]["mem_resp"] == 1
            and self.flush_seen_in_inflight
            and obs == prev_ev
        ):
            self._emit_control(perf_edge="cross_flush_wait_return_alignment")
            self.flush_seen_in_inflight = False


__all__ = ["PtwCoverageMonitor"]
