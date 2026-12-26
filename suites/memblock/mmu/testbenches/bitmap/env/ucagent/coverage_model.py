"""Independent reference model that samples the formal Bitmap cover groups.

The model consumes the single observation path owned by ``BitmapEnv``: for each
rising clock edge it receives the immutable pre-edge and post-edge output
snapshots plus the inputs applied on that edge.  It maintains its own 8-slot
state machine derived from the specification (never from DUT internals) and
classifies every observed event for the 13 formal cover groups in
``ut_project/coverage.py``.

The model is intentionally separate from the DUT so that coverage bins count
what actually happened on the real pins combined with the independent model
prediction (for example a fill-eligible source only reaches the
``shown_with_fill`` bin when the DUT really drives ``io_refill_valid``).
"""

from __future__ import annotations

from typing import Any

FLUSH_FIELDS = (
    ("sfence", "sfence_valid"),
    ("satp", "csr_satp_changed"),
    ("vsatp", "csr_vsatp_changed"),
    ("hgatp", "csr_hgatp_changed"),
    ("priv_virt", "csr_priv_virt_changed"),
)

MASK36 = (1 << 36) - 1
MASK64 = (1 << 64) - 1


def _q_from_req(req_in: dict[str, int]) -> int:
    bmppn = req_in["bmppn"]
    vpn = req_in["vpn"]
    level = req_in["level"]
    n = req_in["n"]
    if level == 0:
        if n:
            return (bmppn & ~0xF) | (vpn & 0xF)
        return bmppn & MASK36
    low = {1: 9, 2: 18, 3: 27}[level]
    mask = (1 << low) - 1
    return (bmppn & ~mask) | (vpn & mask)


def _extract(line: int, q: int) -> tuple[int, int, int]:
    word = (line >> (64 * ((q >> 6) & 7))) & MASK64
    cfs = (word >> (8 * ((q >> 3) & 7))) & 0xFF
    cf = (word >> (q & 0x3F)) & 1
    return word, cfs, cf


def _cfs_from_cache(cache_in: dict[str, int]) -> int:
    value = 0
    for index in range(8):
        value |= (cache_in[f"resp_cfs_{index}"] & 1) << index
    return value


class _Slot:
    __slots__ = (
        "id",
        "vpn",
        "level",
        "way_info",
        "hptw_bypassed",
        "s2xlate",
        "n",
        "q",
        "group",
        "base_entry",
        "state",
        "fill_source",
        "fill_suppress",
        "wait_id",
        "source_slot",
        "result_cf",
        "result_cfs",
    )

    def __init__(self, req_in: dict[str, int], q: int, base: int) -> None:
        self.id = req_in["id"]
        self.vpn = req_in["vpn"]
        self.level = req_in["level"]
        self.way_info = req_in["way_info"]
        self.hptw_bypassed = req_in["hptw_bypassed"]
        self.s2xlate = req_in["s2xlate"]
        self.n = req_in["n"]
        self.q = q
        self.group = q >> 5
        self.base_entry = base
        self.state = "pmp_pending"
        self.fill_source: str | None = None
        self.fill_suppress = False
        self.wait_id: int | None = None
        self.source_slot: int | None = None
        self.result_cf = 0
        self.result_cfs = 0


class BitmapRefModel:
    """Independent slot/group model plus formal coverage sampling."""

    def __init__(self, coverage: Any, *, enabled: bool = True) -> None:
        self.cov = coverage
        self.enabled = enabled
        self.slots: list[_Slot | None] = [None] * 8
        self.slot_word: list[int] = [0] * 8
        self.rr_history = 0
        self.wake_blocked = False
        self._in_reset = False
        self._prev_mask = 0
        self._prev_cache_stalled = False
        self._prev_cache_slot = -1
        self._cache_stall_len = 0
        self._mem_stall_len = 0
        self._resp_stall_len = 0
        self._full_stall_len = 0
        self._prev_result_slot: int | None = None
        self._prev_fill_slot: int | None = None
        self._prev_fill_valid = False
        self._after_full_release_arm = False
        self._expect_first_accept = False
        self._expect_post_reset_rr = False
        self._release_pending = False
        self._prev_was_flush = False
        self._pre_flush_occupancy = 0

    # -- helpers ------------------------------------------------------------

    def _occupancy(self) -> int:
        return sum(1 for slot in self.slots if slot is not None)

    def _lowest_free(self) -> int | None:
        for index, slot in enumerate(self.slots):
            if slot is None:
                return index
        return None

    @staticmethod
    def _mask_bits(mem_in: dict[str, int]) -> int:
        value = 0
        for index in range(8):
            value |= (mem_in[f"req_mask_{index}"] & 1) << index
        return value

    @staticmethod
    def _wake_eligible(slot: _Slot) -> bool:
        return slot.level == 0 and slot.hptw_bypassed == 0 and slot.n == 0

    def _reset_state(self) -> None:
        self.slots = [None] * 8
        self.slot_word = [0] * 8
        self.rr_history = 0
        self.wake_blocked = False
        self._prev_cache_stalled = False
        self._prev_cache_slot = -1
        self._cache_stall_len = 0
        self._mem_stall_len = 0
        self._resp_stall_len = 0
        self._full_stall_len = 0
        self._prev_result_slot = None
        self._prev_fill_slot = None
        self._prev_fill_valid = False
        self._after_full_release_arm = False
        self._release_pending = False
        self._prev_was_flush = False
        self._pre_flush_occupancy = 0

    # -- main entry ---------------------------------------------------------

    def on_edge(self, pre: Any, post: Any, inp: dict[str, dict[str, int]]) -> None:
        if not self.enabled:
            return
        cov = self.cov
        sys_in = inp["sys"]
        req_in = inp["req"]
        pmp_in = inp["pmp"]
        cache_in = inp["cache"]
        mem_in = inp["mem"]
        resp_in = inp["resp"]
        wake_in = inp["wakeup"]

        if sys_in["reset"]:
            self._on_reset_edge(pre, post, inp, sys_in, mem_in)
            return

        if self._in_reset:
            self._in_reset = False
            if not pre.resp_valid:
                cov.sample_reset(event="old_slot_absent")

        # ---- pre-edge state -------------------------------------------------
        occ_before = self._occupancy()
        free_slot = self._lowest_free()
        ready_slots = [
            i for i, s in enumerate(self.slots) if s is not None and s.state == "result_ready"
        ]
        pre_displayed = ready_slots[0] if ready_slots else None
        mem_candidates = [
            i for i, s in enumerate(self.slots) if s is not None and s.state == "mem_candidate"
        ]
        mask_bits = self._mask_bits(mem_in)
        unmasked = [i for i in mem_candidates if not ((mask_bits >> i) & 1)]
        selected: int | None = None
        for step in range(1, 9):
            cand = (self.rr_history + step) % 8
            if cand in unmasked:
                selected = cand
                break
        base_now = sys_in["mbmc_bma"]

        req_valid = bool(req_in["valid"])
        req_ready = bool(pre.req_ready)
        req_fire = req_valid and req_ready
        resp_fire = bool(pre.resp_valid and resp_in["ready"])
        cache_req_valid = bool(pre.cache_req_valid)
        cache_req_ready = bool(cache_in["req_ready"])
        cache_req_fire = cache_req_valid and cache_req_ready
        cache_resp_fire = bool(cache_in["resp_valid"] and pre.cache_resp_ready)
        mem_req_valid = bool(pre.mem_req_valid)
        mem_req_ready = bool(mem_in["req_ready"])
        mem_resp_valid = bool(mem_in["resp_valid"])
        wake_valid = bool(pre.wakeup_valid)
        wake_ready = bool(wake_in["ready"])
        wake_fire = wake_valid and wake_ready
        raw_grant = selected is not None and mem_req_ready
        flush_sources = [name for name, key in FLUSH_FIELDS if sys_in[key]]
        flush_active = bool(flush_sources)
        wake_blocked_before = self.wake_blocked
        arm_this_edge = self._after_full_release_arm

        # ---- flush source classification (every non-reset edge) ------------
        cov.sample_flush(sources=flush_sources, event="watch")
        if (
            self._prev_was_flush
            and self._pre_flush_occupancy > 0
            and occ_before == 0
            and not pre.resp_valid
            and not pre.cache_req_valid
            and not pre.mem_req_valid
        ):
            cov.sample_flush(sources=flush_sources, event="clear_slots_after")

        # ---- reset release / history events ---------------------------------
        if self._expect_first_accept and req_fire:
            cov.sample_reset(event="release_first_accept")
            self._expect_first_accept = False
            self._release_pending = True
        if self._release_pending and resp_fire:
            cov.sample_reset(event="release_normal_complete")
            self._release_pending = False
        if self._expect_post_reset_rr and raw_grant and self.rr_history == 0:
            cov.sample_reset(event="post_reset_rr_initial")
            self._expect_post_reset_rr = False

        # ---- entry classification -------------------------------------------
        req_q: int | None = None
        entry_binding: str | None = None
        pmp_entry: str | None = None
        qaddr_binding = "independent"
        waiter_same_slot: int | None = None
        return_src: _Slot | None = None
        if mem_resp_valid:
            low3 = int(mem_in["resp_id"]) & 7
            return_src = self.slots[low3]
        if req_fire:
            req_q = _q_from_req(req_in)
            req_group = req_q >> 5
            return_bypass = False
            return_cross = False
            if mem_resp_valid and return_src is not None and return_src.state == "mem_wait":
                if return_src.group == req_group:
                    return_bypass = True
                else:
                    return_cross = True
            grant_same = (
                raw_grant
                and selected is not None
                and self.slots[selected] is not None
                and self.slots[selected].group == req_group
            )
            for i, s in enumerate(self.slots):
                if s is not None and s.state == "mem_wait" and s.group == req_group:
                    waiter_same_slot = i
                    break
            if return_bypass:
                entry_binding = "bypass_return_entry"
                pmp_entry = "bypass_return"
                qaddr_binding = "shared"
            elif grant_same:
                entry_binding = "grant_same_cycle"
                pmp_entry = "shared_grant"
                qaddr_binding = "shared"
            elif waiter_same_slot is not None:
                entry_binding = "existing_waiter"
                pmp_entry = "shared_existing"
                qaddr_binding = "shared"
            elif return_cross:
                entry_binding = "bypass_cross_group"
                pmp_entry = "independent"
                qaddr_binding = "independent"
            else:
                entry_binding = "independent"
                pmp_entry = "independent"
                qaddr_binding = "independent"

        # ---- entry coverage -------------------------------------------------
        if req_valid:
            cov.sample_enq(
                req_valid=req_valid,
                req_ready=req_ready,
                occupancy_before=occ_before,
                resp_fire=resp_fire,
                slot=free_slot if (req_fire and free_slot is not None) else -1,
                after_full_release=arm_this_edge and req_fire,
            )
        if req_fire:
            cov.sample_qaddr_accept(
                level=req_in["level"],
                n=req_in["n"],
                vpn=req_in["vpn"],
                base=base_now,
                entry_binding=qaddr_binding,
            )
            cov.sample_pmp_entry(entry_class=pmp_entry)
            cov.sample_bypass_eval(binding_kind=entry_binding)

        # ---- protection decision coverage ----------------------------------
        pending_slots = [
            i for i, s in enumerate(self.slots) if s is not None and s.state == "pmp_pending"
        ]
        if pending_slots and not flush_active:
            cov.sample_pmp_decision(
                ld=bool(pmp_in["resp_ld"]), mmio=bool(pmp_in["resp_mmio"])
            )

        # ---- cache request coverage ----------------------------------------
        if cache_req_fire:
            slot_actual = int(pre.cache_req_order)
            cov.sample_cacheq_request(
                req_valid=True,
                req_ready=True,
                slot=slot_actual,
                stalled_prev=self._prev_cache_stalled,
                candidate_changed_lower=False,
            )
        if cache_req_valid:
            cov.sample_qaddr_tag(path="cache_req")

        if (not flush_active) and any(
            s is not None and s.state == "cache_wait" for s in self.slots
        ):
            cov.sample_cacheq_ready(resp_ready=bool(pre.cache_resp_ready))

        # ---- cache response coverage ---------------------------------------
        matched_cache_slot: int | None = None
        miss_binding: str | None = None
        if cache_resp_fire:
            order = int(cache_in["resp_order"])
            if (
                0 <= order < 8
                and self.slots[order] is not None
                and self.slots[order].state == "cache_wait"
            ):
                matched_cache_slot = order
            order_matched = matched_cache_slot is not None
            hit = bool(cache_in["resp_hit"])
            target_q_low3 = (
                (self.slots[matched_cache_slot].q & 7) if order_matched else -1
            )
            hit_with_bypass = False
            if (
                order_matched
                and hit
                and mem_resp_valid
                and return_src is not None
                and return_src.state == "mem_wait"
                and return_src.group == self.slots[matched_cache_slot].group
            ):
                hit_with_bypass = True
            cov.sample_cacheq_response(
                order_matched=order_matched,
                hit=hit,
                target_q_low3=target_q_low3,
                hit_with_same_group_return=hit_with_bypass,
            )
            if order_matched and not hit:
                mg = self.slots[matched_cache_slot].group
                m_bypass = False
                m_cross = False
                if (
                    mem_resp_valid
                    and return_src is not None
                    and return_src.state == "mem_wait"
                ):
                    if return_src.group == mg:
                        m_bypass = True
                    else:
                        m_cross = True
                m_grant = (
                    raw_grant
                    and selected is not None
                    and self.slots[selected] is not None
                    and self.slots[selected].group == mg
                )
                m_waiter = any(
                    s is not None and s.state == "mem_wait" and s.group == mg
                    for s in self.slots
                )
                if m_bypass:
                    miss_binding = "bypass_return_miss"
                elif m_grant:
                    miss_binding = "grant_same_cycle"
                elif m_waiter:
                    miss_binding = "existing_waiter"
                elif m_cross:
                    miss_binding = "bypass_cross_group"
                else:
                    miss_binding = "independent"
                cov.sample_bypass_eval(binding_kind=miss_binding)

        # ---- memory read coverage ------------------------------------------
        mem_event = "inactive"
        if flush_active and raw_grant:
            mem_event = "flush_gated_grant"
        elif mem_req_valid and mem_req_ready:
            mem_event = "handshake"
        elif mem_req_valid and not mem_req_ready:
            if mask_bits != self._prev_mask:
                mem_event = "mask_change_reselect"
            else:
                mem_event = "stalled_ready0"
        elif not mem_req_valid:
            if mask_bits == 0xFF and len(mem_candidates) > 0:
                mem_event = "all_masked_wait"
        if mem_event != "inactive":
            slot_cov = -1
            rr_hist = -1
            rr_step = "none"
            bound = 0
            base_live = "none"
            if mem_event == "handshake":
                slot_cov = int(pre.mem_req_id) - 8
                rr_hist = self.rr_history
                rr_step = "advance" if slot_cov > self.rr_history else "wrap"
                sel = selected if selected is not None else slot_cov
                grp = (
                    self.slots[sel].group
                    if (0 <= sel < 8 and self.slots[sel] is not None)
                    else None
                )
                bound = sum(
                    1
                    for s in self.slots
                    if s is not None and s.state == "mem_candidate" and s.group == grp
                )
                if 0 <= sel < 8 and self.slots[sel] is not None:
                    base_live = (
                        "changed" if base_now != self.slots[sel].base_entry else "stable"
                    )
                else:
                    base_live = "stable"
            cov.sample_memread(
                event=mem_event,
                mask_bits=mask_bits,
                slot=slot_cov,
                rr_history=rr_hist,
                rr_step=rr_step,
                bound_slots=bound,
                base_live=base_live,
            )
            if mem_event == "stalled_ready0":
                cov.sample_wait(
                    event="mem_req_stalled", stall_length=self._mem_stall_len + 1
                )
            elif mem_event == "mask_change_reselect":
                cov.sample_wait(
                    event="mem_req_mask_reselect", stall_length=self._mem_stall_len + 1
                )
            elif mem_event == "all_masked_wait":
                cov.sample_wait(event="all_masked_wait", stall_length=None)

        # ---- memory return coverage ----------------------------------------
        mem_resp_matched_slots: list[int] = []
        if mem_resp_valid:
            resp_id = int(mem_in["resp_id"])
            wait_slots = [
                i
                for i, s in enumerate(self.slots)
                if s is not None and s.state == "mem_wait"
            ]
            exact_slots = [
                i for i in wait_slots if self.slots[i].wait_id == resp_id  # type: ignore[union-attr]
            ]
            if exact_slots:
                bound = len(exact_slots)
                for i in exact_slots:
                    q = self.slots[i].q  # type: ignore[union-attr]
                    cov.sample_memdata_return(
                        id_match="exact_match",
                        extract_valid=True,
                        word_index=(q >> 6) & 7,
                        byte_index=(q >> 3) & 7,
                        bit_index=q & 0x3F,
                        bound_slots=bound,
                    )
            else:
                if any(
                    (self.slots[i].wait_id & 7) == (resp_id & 7)  # type: ignore[union-attr,operator]
                    for i in wait_slots
                ):
                    id_match = "low_alias_only"
                else:
                    id_match = "unmatched"
                cov.sample_memdata_return(id_match=id_match, extract_valid=False)
            mem_resp_matched_slots = exact_slots

        # ---- full slot wait coverage ---------------------------------------
        if req_valid and not req_ready and occ_before == 8:
            cov.sample_wait(
                event="full_slot_wait", stall_length=self._full_stall_len + 1
            )

        # ---- flush gating / non-source control coverage --------------------
        if flush_active:
            if (
                any(s is not None and s.state == "cache_req" for s in self.slots)
                and not cache_req_valid
            ):
                cov.sample_flush(sources=flush_sources, event="gate_cache_req")
            if len(mem_candidates) > 0 and not mem_req_valid:
                cov.sample_flush(sources=flush_sources, event="gate_mem_req")
            if (
                any(s is not None and s.state == "cache_wait" for s in self.slots)
                and not pre.cache_resp_ready
            ):
                cov.sample_flush(sources=flush_sources, event="gate_cache_resp_ready")
            if pre.req_ready or pre.resp_valid or pre.wakeup_valid or pre.refill_valid:
                cov.sample_flush(sources=flush_sources, event="nongate_paths_active")
            if wake_blocked_before or wake_valid or post.wakeup_valid:
                cov.sample_flush(sources=flush_sources, event="wake_preserved")
            if (not req_fire) and pre.pmp_addr == post.pmp_addr:
                cov.sample_flush(sources=flush_sources, event="pmpreg_preserved")
            if req_fire:
                cov.sample_flush(sources=flush_sources, event="priority_entry_handshake")
        else:
            if (
                pre.req_ready
                or pre.resp_valid
                or pre.wakeup_valid
                or pre.refill_valid
                or pre.cache_req_valid
                or pre.mem_req_valid
                or pre.cache_resp_ready
                or req_fire
            ):
                cov.sample_flush(sources=[], event="no_source_control")

        # ---- wake stall fallback (display consumed on the same edge) --------
        pre_stall_fields = None
        if (
            (not wake_blocked_before)
            and wake_valid
            and (not wake_ready)
            and (not post.resp_valid)
            and pre_displayed is not None
            and self.slots[pre_displayed] is not None
        ):
            s = self.slots[pre_displayed]
            pre_stall_fields = (s.level, s.hptw_bypassed, s.n, s.result_cf)

        # ================= state transitions at the edge ====================
        # 1) memory return writes matched waiting slots
        if mem_resp_valid and mem_resp_matched_slots:
            line = int(mem_in["resp_value"])
            for i in mem_resp_matched_slots:
                s = self.slots[i]
                assert s is not None
                word, cfs, cf = _extract(line, s.q)
                self.slot_word[i] = word
                s.result_cf = cf
                s.result_cfs = cfs
                s.state = "result_ready"

        # 2) memory read grant binds same-group candidates
        if (
            raw_grant
            and not flush_active
            and selected is not None
            and self.slots[selected] is not None
        ):
            g = selected
            grp = self.slots[g].group
            wid = 8 + g
            gs = self.slots[g]
            if gs.fill_source is None:
                gs.fill_source = "independent_miss"
            gs.state = "mem_wait"
            gs.wait_id = wid
            gs.source_slot = g
            for i, s in enumerate(self.slots):
                if i == g or s is None:
                    continue
                if s.state == "mem_candidate" and s.group == grp:
                    if not s.fill_suppress:
                        s.fill_source = "deferred_merge_miss"
                    s.state = "mem_wait"
                    s.wait_id = wid
                    s.source_slot = g

        # 3) cache response updates
        if cache_resp_fire and matched_cache_slot is not None:
            s = self.slots[matched_cache_slot]
            assert s is not None
            if bool(cache_in["resp_hit"]):
                cfs = _cfs_from_cache(cache_in)
                s.result_cf = (cfs >> (s.q & 7)) & 1
                s.result_cfs = cfs
                s.fill_source = "cache_hit"
                s.fill_suppress = True
                s.state = "result_ready"
            elif miss_binding == "bypass_return_miss":
                line = int(mem_in["resp_value"])
                word, cfs, cf = _extract(line, s.q)
                self.slot_word[matched_cache_slot] = word
                s.result_cf = cf
                s.result_cfs = cfs
                s.fill_source = "bypass_return_miss"
                s.fill_suppress = True
                s.state = "result_ready"
            elif miss_binding == "grant_same_cycle":
                s.state = "mem_wait"
                s.wait_id = 8 + selected  # type: ignore[operator]
                s.source_slot = selected
                s.fill_source = "grant_merged"
                s.fill_suppress = True
            elif miss_binding == "existing_waiter":
                waiter = None
                for i2, s2 in enumerate(self.slots):
                    if (
                        i2 != matched_cache_slot
                        and s2 is not None
                        and s2.state == "mem_wait"
                        and s2.group == s.group
                    ):
                        waiter = s2
                        break
                if waiter is not None:
                    s.state = "mem_wait"
                    s.wait_id = waiter.wait_id
                    s.source_slot = waiter.source_slot
                else:
                    s.state = "mem_candidate"
                s.fill_source = "early_shared_entry"
                s.fill_suppress = True
            else:
                s.state = "mem_candidate"
                s.fill_source = "independent_miss"
                s.fill_suppress = False

        # 4) new entry allocation
        if req_fire and not flush_active and free_slot is not None and req_q is not None:
            s = _Slot(req_in, req_q, base_now)
            if entry_binding == "bypass_return_entry":
                line = int(mem_in["resp_value"])
                word, cfs, cf = _extract(line, s.q)
                self.slot_word[free_slot] = word
                s.result_cf = cf
                s.result_cfs = cfs
                s.fill_source = "bypass_return_entry"
                s.fill_suppress = True
                s.state = "result_ready"
            elif entry_binding == "grant_same_cycle":
                s.state = "mem_wait"
                s.wait_id = 8 + selected  # type: ignore[operator]
                s.source_slot = selected
                s.fill_source = "grant_merged"
                s.fill_suppress = True
            elif entry_binding == "existing_waiter":
                waiter = self.slots[waiter_same_slot] if waiter_same_slot is not None else None
                if waiter is not None:
                    s.state = "mem_wait"
                    s.wait_id = waiter.wait_id
                    s.source_slot = waiter.source_slot
                s.fill_source = "early_shared_entry"
                s.fill_suppress = True
            else:
                s.state = "pmp_pending"
                s.fill_source = None
                s.fill_suppress = False
            self.slots[free_slot] = s

        # 5) protection decision transitions
        if pending_slots and not flush_active:
            fault = bool(pmp_in["resp_ld"]) or bool(pmp_in["resp_mmio"])
            for i in pending_slots:
                s = self.slots[i]
                if s is None or s.state != "pmp_pending":
                    continue
                if fault:
                    s.result_cf = 1
                    s.result_cfs = 0xFF
                    s.fill_source = "pmp_fault"
                    s.fill_suppress = False
                    s.state = "result_ready"
                else:
                    s.state = "cache_req"

        # 6) cache request handshake
        if cache_req_fire:
            slot_actual = int(pre.cache_req_order)
            if (
                0 <= slot_actual < 8
                and self.slots[slot_actual] is not None
                and self.slots[slot_actual].state == "cache_req"
            ):
                self.slots[slot_actual].state = "cache_wait"

        # 7) response handshake consumes displayed slot
        if resp_fire:
            consumed = pre_displayed
            if consumed is None:
                for i, s in enumerate(self.slots):
                    if s is not None and s.state == "result_ready" and s.id == pre.resp_id:
                        consumed = i
                        break
            if consumed is not None and self.slots[consumed] is not None:
                self.slots[consumed] = None

        # 8) flush clears all slot occupancy (ahead of same-edge alloc/return)
        if flush_active:
            self.slots = [None] * 8

        # 9) round-robin history updates on the raw grant event
        if raw_grant and selected is not None:
            self.rr_history = selected

        # 10) wake backlog state
        new_blocked = False
        if wake_fire:
            self.wake_blocked = False
        elif wake_blocked_before:
            self.wake_blocked = True
        elif (wake_valid and not wake_ready) or (
            bool(post.wakeup_valid) and not wake_ready
        ):
            self.wake_blocked = True
            new_blocked = True

        # ================= post-edge coverage sampling ======================
        post_ready_slots = [
            i for i, s in enumerate(self.slots) if s is not None and s.state == "result_ready"
        ]
        post_displayed = post_ready_slots[0] if post_ready_slots else None
        post_resp_valid = bool(post.resp_valid)
        post_wake_valid = bool(post.wakeup_valid)

        # result display / handshake / replace / withdraw
        if resp_fire:
            cov.sample_result(
                present=True,
                ready=True,
                slot=pre_displayed if pre_displayed is not None else -1,
                pending_ready_count=len(ready_slots),
                replaced_lower=False,
                withdrawn_by_wake=False,
            )
        elif post_resp_valid:
            replaced = (
                self._prev_result_slot is not None
                and post_displayed is not None
                and post_displayed < self._prev_result_slot
            )
            cov.sample_result(
                present=True,
                ready=False,
                slot=post_displayed if post_displayed is not None else -1,
                pending_ready_count=len(post_ready_slots),
                replaced_lower=replaced,
                withdrawn_by_wake=False,
            )
            if replaced:
                cov.sample_wait(
                    event="resp_reselect_lower", stall_length=self._resp_stall_len + 1
                )
            elif not resp_in["ready"]:
                cov.sample_wait(
                    event="resp_stalled", stall_length=self._resp_stall_len + 1
                )
        elif post_wake_valid and self.wake_blocked and post_ready_slots:
            cov.sample_result(
                present=False,
                ready=False,
                slot=-1,
                pending_ready_count=len(post_ready_slots),
                replaced_lower=False,
                withdrawn_by_wake=True,
            )

        # cache request presentation (stalled or lower-slot reselect)
        post_cache_valid = bool(post.cache_req_valid)
        if (not cache_req_fire) and post_cache_valid:
            slot_post = int(post.cache_req_order)
            changed_lower = (
                self._prev_cache_stalled
                and self._prev_cache_slot >= 0
                and slot_post < self._prev_cache_slot
            )
            cov.sample_cacheq_request(
                req_valid=True,
                req_ready=False,
                slot=slot_post,
                stalled_prev=self._prev_cache_stalled,
                candidate_changed_lower=changed_lower,
            )
            stall_len = self._cache_stall_len + 1
            if changed_lower:
                cov.sample_wait(event="cache_req_reselect", stall_length=stall_len)
            else:
                cov.sample_wait(event="cache_req_stalled", stall_length=stall_len)

        # wake display sampling
        if post_resp_valid and post_displayed is not None:
            s = self.slots[post_displayed]
            assert s is not None
            cov.sample_wake_display(
                level=s.level,
                hptw_bypassed=s.hptw_bypassed,
                n=s.n,
                cf=s.result_cf,
                wake_valid=post_wake_valid,
                wake_ready=wake_ready,
            )
        elif pre_stall_fields is not None and not post_resp_valid:
            level, bypassed, n, cf = pre_stall_fields
            cov.sample_wake_display(
                level=level,
                hptw_bypassed=bypassed,
                n=n,
                cf=cf,
                wake_valid=True,
                wake_ready=False,
            )

        # wake held / resume / flush / suppress
        if wake_blocked_before and wake_valid and not wake_ready:
            cov.sample_wake_event(event="held_multi_cycle")
        if self.wake_blocked and post_wake_valid and not post_resp_valid:
            cov.sample_wait(event="wake_blocked_suppress", stall_length=None)
            for s in self.slots:
                if (
                    s is not None
                    and s.state == "result_ready"
                    and not s.fill_suppress
                ):
                    cov.sample_fill(
                        source=(s.fill_source or "independent_miss"),
                        event="suppressed_by_wake_stall",
                    )
                    break
        if wake_fire and wake_blocked_before and post_resp_valid:
            cov.sample_wake_event(event="resume_after_handshake")
            cov.sample_wait(event="wake_blocked_resume", stall_length=None)
        if flush_active and (wake_blocked_before or wake_valid or post_wake_valid):
            cov.sample_wake_event(event="flush_held")

        # fill display sampling
        if post_resp_valid and post_displayed is not None:
            s = self.slots[post_displayed]
            assert s is not None
            src = s.fill_source or "independent_miss"
            actual_fill = bool(post.refill_valid)
            cov.sample_fill(
                source=src,
                event="shown_with_fill" if actual_fill else "shown_suppressed",
            )
            if (
                actual_fill
                and self._prev_fill_valid
                and self._prev_fill_slot == post_displayed
            ):
                cov.sample_fill(source=src, event="repeated_while_waiting")

        # qaddr tag paths observed on outputs
        if post_wake_valid:
            cov.sample_qaddr_tag(path="wake")
        if post.refill_valid:
            cov.sample_qaddr_tag(path="refill")

        # ---- tracking updates ----------------------------------------------
        if post_resp_valid and not resp_fire and not resp_in["ready"]:
            self._resp_stall_len += 1
        else:
            self._resp_stall_len = 0

        if resp_fire:
            self._prev_result_slot = None
        elif post_resp_valid and post_displayed is not None:
            self._prev_result_slot = post_displayed
        else:
            self._prev_result_slot = None

        if post_resp_valid and post_displayed is not None:
            self._prev_fill_slot = post_displayed
            self._prev_fill_valid = bool(post.refill_valid)
        else:
            self._prev_fill_slot = None
            self._prev_fill_valid = False

        if cache_req_fire:
            self._prev_cache_stalled = False
            self._prev_cache_slot = -1
            self._cache_stall_len = 0
        elif post_cache_valid:
            self._prev_cache_stalled = True
            self._prev_cache_slot = int(post.cache_req_order)
            self._cache_stall_len += 1
        else:
            self._prev_cache_stalled = False
            self._prev_cache_slot = -1
            self._cache_stall_len = 0

        if mem_req_valid and not mem_req_ready:
            self._mem_stall_len += 1
        else:
            self._mem_stall_len = 0

        if req_valid and not req_ready and occ_before == 8:
            self._full_stall_len += 1
        else:
            self._full_stall_len = 0

        self._after_full_release_arm = occ_before == 8 and resp_fire
        self._prev_mask = mask_bits
        if flush_active:
            self._prev_was_flush = True
            self._pre_flush_occupancy = occ_before
        else:
            self._prev_was_flush = False
            self._pre_flush_occupancy = 0

    # -- reset handling -----------------------------------------------------

    def _on_reset_edge(
        self,
        pre: Any,
        post: Any,
        inp: dict[str, dict[str, int]],
        sys_in: dict[str, int],
        mem_in: dict[str, int],
    ) -> None:
        cov = self.cov
        if not self._in_reset:
            occ = self._occupancy()
            wake_pending = self.wake_blocked or any(
                s is not None and s.state == "result_ready" and self._wake_eligible(s)
                for s in self.slots
            )
            if occ == 0 and not self.wake_blocked:
                cov.sample_reset(event="assert_idle")
            else:
                cov.sample_reset(event="assert_inflight")
            if wake_pending:
                cov.sample_wake_event(event="reset_cleared")
                cov.sample_reset(event="wake_cleared")
            self._in_reset = True
        cov.sample_reset(event="hold_outputs_checked")
        self._reset_state()
        self._prev_mask = self._mask_bits(mem_in)
        self._expect_first_accept = True
        self._expect_post_reset_rr = True
