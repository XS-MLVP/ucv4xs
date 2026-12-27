"""Passive functional-coverage observer for the ``mem_unit`` environment.

The observer is attached to :class:`env.MemUnitEnv` for real-DUT functional
cases only (``selftest``/``envcheck``/``modelcheck`` cases leave it disabled).
It never drives pins, never advances the clock and never alters the DUT state.

For every sampled rising edge the environment hands it:

* ``pre_comb`` - the DUT output snapshot sampled in the drive window after the
  current inputs were applied and combinational logic settled (state ``S(T)``
  plus inputs ``I(T)``);
* ``post`` - the DUT output snapshot captured at the rising edge (state
  ``S(T+1)`` plus the same still-applied inputs);
* ``inputs`` - the input channels driven for that edge.

Classification uses the observed DUT snapshots.  Per-slot state bits that the
module does not export on ``io_memInfo_*`` (``s_issueReq``/``s_issueDat``/
``w_dbid``/``w_comp``/``beatValids``/slot data, see OBS-03 in the design spec)
are tracked by a shadow :class:`model.MemUnitModel` fed only with the
driven inputs.  Every cycle is cross-checked: the shadow's predicted output
set must equal the observed ``pre_comb`` and ``post`` snapshots before any
event is counted, so a diverging DUT cannot earn coverage credit.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from suites.cache.llc.testbenches.mem_unit.coverage import SAMPLE_KEYS, MemUnitCoverage

from suites.cache.llc.testbenches.mem_unit.model import (
    BLOCK_OPCODES,
    BYPASS_CHANNEL_1_DATA_ID,
    BYPASS_OPCODE,
    OPCODE_0X04,
    OPCODE_0X05,
    OPCODE_0X06,
    OPCODE_0X1D,
    S4_FIXED_SIZE,
    SLOT_COUNT,
    TXDAT_TASK_FIELDS,
    TXREQ_FIELDS,
    MemUnitModel,
)

UNSET = "_unset"
DATA_MASK = (1 << 256) - 1


def _outputs_match(snapshot: Any, expected: Mapping[str, Any]) -> bool:
    """Compare one observed snapshot with the shadow model's output set."""
    return (
        snapshot.mem_info_dicts() == expected["mem_info"]
        and dict(snapshot.txreq) == expected["txreq"]
        and dict(snapshot.txdat) == expected["txdat"]
        and dict(snapshot.bypass_data_0) == expected["bypass_data_0"]
        and dict(snapshot.bypass_data_1) == expected["bypass_data_1"]
        and snapshot.urgent_read_ready == expected["urgent_read_ready"]
    )


def _popcount(value: int) -> int:
    return bin(value).count("1")


def _txdat_candidate_count(slots: Sequence[Any]) -> str:
    eligible = [
        i
        for i, s in enumerate(slots)
        if s.valid
        and s.w_dat_rsp
        and s.task["chiOpcode"] == OPCODE_0X1D
        and s.s_issue_req
        and s.w_dbid
        and not s.s_issue_dat
    ]
    if not eligible:
        return "no_candidate"
    return "single_candidate" if len(eligible) == 1 else "multi_candidate"


def _slot_identity(slot: Any) -> tuple[int, int, int, int]:
    return (slot.set, slot.tag, slot.opcode, slot.reqID)


def _task_identity(task: Mapping[str, Any]) -> tuple[int, int, int, int]:
    return (
        int(task["set"]),
        int(task["tag"]),
        int(task["chiOpcode"]),
        int(task["reqID"]),
    )


def _txreq_matches_task(payload: Mapping[str, Any], task: Mapping[str, Any]) -> bool:
    if not payload.get("valid"):
        return False
    return all(int(payload[name]) == int(task[name]) for name in TXREQ_FIELDS)


def _txdat_matches_slot(payload: Mapping[str, Any], slot: Any) -> bool:
    if not payload.get("valid"):
        return False
    for name in TXDAT_TASK_FIELDS:
        if int(payload[name]) != int(slot.task[name]):
            return False
    return int(payload["data_0"]) == int(slot.data_0) and int(
        payload["data_1"]
    ) == int(slot.data_1)


def _urgent_payload_matches(payload: Mapping[str, Any], urgent: Mapping[str, Any]) -> bool:
    return (
        bool(payload.get("valid"))
        and int(payload["set"]) == int(urgent["set"])
        and int(payload["bank"]) == int(urgent["bank"])
        and int(payload["tag"]) == int(urgent["tag"])
        and int(payload["tgtID"]) == int(urgent["tgtID"])
        and int(payload["srcID"]) == int(urgent["srcID"])
        and int(payload["txnID"]) == int(urgent["txnID"])
        and int(payload["pCrdType"]) == int(urgent["pCrdType"])
        and int(payload["chiOpcode"]) == OPCODE_0X04
        and int(payload["size"]) == S4_FIXED_SIZE
    )


class CoverageObserver:
    """Classify observed DUT edges into the eight formal functional groups."""

    def __init__(self, *, instance_prefix: str = "mem_unit") -> None:
        self.cov = MemUnitCoverage(instance_prefix=instance_prefix)
        self.model = MemUnitModel()
        self.reset_active = False
        self._reset_had_valid = False
        self._post_reset_first_txreq = False
        self._post_reset_first_txdat = False
        self._post_reset_realloc = False
        self._freed_last_edge: set[int] = set()
        self._slot_used: set[int] = set()
        self._slot_freed: set[int] = set()
        self._slot_origin: dict[int, str] = {}
        self._slot_beat_data: dict[int, dict[int, int]] = {}
        self._prev_txreq_ready0: dict[str, int] | None = None
        self._prev_txdat_ready0: dict[str, int] | None = None
        self._prev_bypass_valid = 0
        self._prev_blocked: tuple[bool, int | None] = (False, None)
        self._pending_txdat_free: tuple[int, str] | None = None
        self.mismatch_count = 0

    # -- reset hooks ------------------------------------------------------
    def on_reset_assert(self, previous_snapshot: Any | None) -> None:
        """Reset the shadow state when the DUT reset pin is asserted."""
        had_valid = bool(
            previous_snapshot is not None and previous_snapshot.valid_slots()
        )
        self._reset_had_valid = had_valid
        self.reset_active = True
        self.model.reset()
        self._freed_last_edge.clear()
        self._slot_used.clear()
        self._slot_freed.clear()
        self._slot_origin.clear()
        self._slot_beat_data.clear()
        self._prev_txreq_ready0 = None
        self._prev_txdat_ready0 = None
        self._prev_bypass_valid = 0
        self._prev_blocked = (False, None)
        self._pending_txdat_free = None
        if had_valid:
            payload = self._blank("reset")
            payload["gate_reset_inflight_event"] = True
            payload["reset_inflight_diag"] = "inflight_reset_observed"
            self.cov.sample_reset(payload)

    def on_reset_release(self) -> None:
        """Called when the reset pin is deasserted (before the release edge)."""
        self.reset_active = False
        self._post_reset_first_txreq = False
        self._post_reset_first_txdat = False
        self._post_reset_realloc = False
        self._pending_txdat_free = None

    def _observe_reset_edge(self, post: Any) -> None:
        cleared = all(not slot.valid for slot in post.mem_info)
        quiet = (
            cleared
            and not post.txreq["valid"]
            and not post.txdat["valid"]
            and not post.bypass_data_0["valid"]
            and not post.bypass_data_1["valid"]
            and not post.urgent_read_ready
        )
        if cleared:
            payload = self._blank("reset")
            payload["gate_reset_event"] = True
            payload["reset_case"] = "buffer_cleared"
            self.cov.sample_reset(payload)
        if quiet:
            payload = self._blank("reset")
            payload["gate_reset_event"] = True
            payload["reset_case"] = "outputs_quiet"
            self.cov.sample_reset(payload)

    # -- helpers ----------------------------------------------------------
    @staticmethod
    def _blank(group: str) -> dict[str, Any]:
        payload: dict[str, Any] = {}
        for key in SAMPLE_KEYS[group]:
            payload[key] = False if key.startswith("gate_") else UNSET
        return payload

    def _sample_reset_case(self, case: str) -> None:
        payload = self._blank("reset")
        payload["gate_reset_event"] = True
        payload["reset_case"] = case
        self.cov.sample_reset(payload)

    # -- main cycle entry -------------------------------------------------
    def observe_cycle(
        self,
        *,
        pre_comb: Any,
        post: Any,
        inputs: Mapping[str, Any],
        reset_active: bool,
    ) -> None:
        if reset_active or self.reset_active:
            self._observe_reset_edge(post)
            return

        old_slots = [slot.copy() for slot in self.model.slots]
        txreq_last_before = self.model.txreq_arb.last_chosen
        txdat_last_before = self.model.txdat_arb.last_chosen
        comb = self.model._evaluate(inputs)
        pre_expected = comb["outputs"]
        pre_match = _outputs_match(pre_comb, pre_expected)
        post_shadow = self.model.step(inputs)
        post_match = _outputs_match(post, post_shadow)
        new_slots = self.model.slots

        pre_mem = list(pre_comb.mem_info)
        post_mem = list(post.mem_info)
        valid_before = [i for i, slot in enumerate(pre_mem) if slot.valid]
        valid_after = [i for i, slot in enumerate(post_mem) if slot.valid]
        new_slots_idx = [i for i in range(SLOT_COUNT) if not pre_mem[i].valid and post_mem[i].valid]
        released_idx = [i for i in range(SLOT_COUNT) if pre_mem[i].valid and not post_mem[i].valid]
        n_valid = len(valid_before)

        s6 = inputs["alloc_s6"]
        s4 = inputs["alloc_s4"]
        ur = inputs["urgent_read_req"]
        sn = inputs["sn_rxrsp"]
        rn = inputs["rn_rxdat"]
        rnr = inputs["rn_rxrsp"]
        txreq_ready = int(inputs["txreq_ready"]["ready"])
        txdat_ready = int(inputs["txdat_ready"]["ready"])

        # Observed allocations: a newly-valid slot whose identity and initial
        # w_datRsp match the driven task.
        s6_obs_slot: int | None = None
        if s6["valid"]:
            for i in new_slots_idx:
                slot = post_mem[i]
                if _slot_identity(slot) == _task_identity(s6["task"]):
                    s6_obs_slot = i
                    break
        s4_obs_slot: int | None = None
        if s4["valid"]:
            for i in new_slots_idx:
                if i == s6_obs_slot:
                    continue
                slot = post_mem[i]
                if (
                    _slot_identity(slot) == _task_identity(s4["task"])
                    and int(slot.w_datRsp) == int(s4["state"]["w_datRsp"])
                ):
                    s4_obs_slot = i
                    break

        ctx = _CycleContext(
            pre_comb=pre_comb,
            post=post,
            inputs=inputs,
            old_slots=old_slots,
            new_slots=new_slots,
            comb=comb,
            pre_mem=pre_mem,
            post_mem=post_mem,
            new_slots_idx=new_slots_idx,
            released_idx=released_idx,
            n_valid=n_valid,
            s6=s6,
            s4=s4,
            ur=ur,
            sn=sn,
            rn=rn,
            rnr=rnr,
            txreq_ready=txreq_ready,
            txdat_ready=txdat_ready,
            s6_obs_slot=s6_obs_slot,
            s4_obs_slot=s4_obs_slot,
            txreq_last_before=txreq_last_before,
            txdat_last_before=txdat_last_before,
            consistent=pre_match and post_match,
        )

        if not ctx.consistent:
            self.mismatch_count += 1
            self._pending_txdat_free = None
            self._update_tracking(ctx)
            return

        self._sample_alloc(ctx)
        self._sample_state(ctx)
        self._sample_txreq(ctx)
        self._sample_txdat(ctx)
        self._sample_resp(ctx)
        self._sample_bypass(ctx)
        self._sample_meminfo(ctx)
        self._sample_post_reset(ctx)
        self._update_tracking(ctx)

    def _update_tracking(self, ctx: "_CycleContext") -> None:
        self._freed_last_edge = set(ctx.released_idx)
        for i in ctx.new_slots_idx:
            self._slot_used.add(i)
            if i in self._slot_freed:
                self._slot_freed.discard(i)
            if i == ctx.s6_obs_slot:
                self._slot_origin[i] = "s6"
                self._slot_beat_data.pop(i, None)
            elif i == ctx.s4_obs_slot:
                self._slot_origin[i] = "s4"
        for i in ctx.released_idx:
            self._slot_freed.add(i)
        if ctx.pre_comb.txreq["valid"] and not ctx.txreq_ready:
            self._prev_txreq_ready0 = dict(ctx.pre_comb.txreq)
        else:
            self._prev_txreq_ready0 = None
        if ctx.pre_comb.txdat["valid"] and not ctx.txdat_ready:
            self._prev_txdat_ready0 = dict(ctx.pre_comb.txdat)
        else:
            self._prev_txdat_ready0 = None
        self._prev_bypass_valid = int(ctx.post.bypass_data_0["valid"])
        self._prev_blocked = (
            bool(ctx.comb["txreq_blocked"] and not ctx.comb["urgent_direct"]),
            ctx.comb["txreq_chosen"],
        )

    # -- FG-ALLOC ---------------------------------------------------------
    def _sample_alloc(self, ctx: "_CycleContext") -> None:
        p = self._blank("alloc")
        s6 = ctx.s6
        s4 = ctx.s4
        n_valid = ctx.n_valid
        p["s6_request_present"] = "present" if s6["valid"] else "absent"
        p["s4_request_present"] = "present" if s4["valid"] else "absent"
        p["gate_any_alloc_valid"] = bool(s6["valid"] or s4["valid"])
        p["gate_s6_valid"] = bool(s6["valid"])
        p["gate_s4_valid"] = bool(s4["valid"])
        p["gate_s6_accepted"] = ctx.s6_obs_slot is not None
        p["gate_s4_accepted"] = ctx.s4_obs_slot is not None

        occupancy = (
            "empty"
            if n_valid == 0
            else "full"
            if n_valid == 16
            else "one_free"
            if n_valid == 15
            else "partial"
        )
        p["alloc_occupancy"] = occupancy

        if ctx.s6_obs_slot is not None:
            slot = ctx.s6_obs_slot
            p["s6_alloc_target"] = (
                "slot_0" if slot == 0 else "slot_15" if slot == 15 else "slot_1_14"
            )
            p["s6_alloc_outcome"] = (
                "accepted_empty"
                if n_valid == 0
                else "accepted_one_free"
                if n_valid == 15
                else "accepted_hole"
            )
            d0 = int(s6["data"]["data_0"])
            d1 = int(s6["data"]["data_1"])
            if d0 == 0 and d1 == 0:
                pattern = "both_zero"
            elif d0 == DATA_MASK and d1 == DATA_MASK:
                pattern = "both_ones"
            elif _popcount(d0) == 1 or _popcount(d1) == 1:
                pattern = "single_bit_walk"
            elif d0 != d1:
                pattern = "distinct_beats"
            else:
                pattern = UNSET
            p["s6_data_pattern"] = pattern
        elif s6["valid"] and n_valid == 16:
            p["s6_alloc_outcome"] = "dropped_full"

        if s4["valid"]:
            if ctx.comb["bypass_s4"]:
                p["s4_alloc_outcome"] = "suppressed_by_bypass"
            elif ctx.s4_obs_slot is not None:
                p["s4_alloc_outcome"] = (
                    "accepted_empty"
                    if n_valid == 0
                    else "accepted_one_free"
                    if n_valid == 15
                    else "accepted_hole"
                )
            elif n_valid == 16:
                p["s4_alloc_outcome"] = "dropped_full"
            elif n_valid == 15 and s6["valid"]:
                p["s4_alloc_outcome"] = "dropped_s6_took_last"
            else:
                p["s4_alloc_outcome"] = "dropped_full"

        if ctx.s4_obs_slot is not None:
            state = s4["state"]
            p["s4_init_w_datrsp"] = "one" if state["w_datRsp"] else "zero"
            p["s4_init_w_dbid"] = "one" if state["w_dbid"] else "zero"
            p["s4_init_s_issuedat"] = "one" if state["s_issueDat"] else "zero"
            p["s4_init_w_comp"] = "one" if state["w_comp"] else "zero"

        # s4 task observed on txreq: check the forced CHI defaults.
        if (
            ctx.pre_comb.txreq["valid"]
            and not ctx.comb["urgent_direct"]
            and ctx.comb["txreq_chosen"] is not None
        ):
            chosen = ctx.comb["txreq_chosen"]
            if (
                self._slot_origin.get(chosen) == "s4"
                and _txreq_matches_task(ctx.pre_comb.txreq, ctx.old_slots[chosen].task)
                and int(ctx.pre_comb.txreq["size"]) == S4_FIXED_SIZE
                and int(ctx.pre_comb.txreq["expCompAck"]) == 0
                and int(ctx.pre_comb.txreq["allowRetry"]) == 1
                and int(ctx.pre_comb.txreq["order"]) == 0
                and int(ctx.pre_comb.txreq["memAttr_allocate"]) == 0
                and int(ctx.pre_comb.txreq["memAttr_cacheable"]) == 0
                and int(ctx.pre_comb.txreq["memAttr_device"]) == 0
                and int(ctx.pre_comb.txreq["memAttr_ewa"]) == 0
                and int(ctx.pre_comb.txreq["snpAttr"]) == 0
            ):
                p["gate_s4_txreq_observed"] = True
                p["s4_forced_profile"] = "forced_defaults_observed"

        # Simultaneous accepted pair.
        if ctx.s6_obs_slot is not None and ctx.s4_obs_slot is not None:
            p["gate_simul_both_accepted"] = True
            p["simul_pair_relation"] = (
                "empty_buffer_pair" if n_valid == 0 else "hole_buffer_pair"
            )

        # Release/allocation boundary.
        any_alloc = bool(s6["valid"] or s4["valid"])
        if (
            any_alloc
            and n_valid == 16
            and ctx.released_idx
            and not ctx.new_slots_idx
        ):
            p["gate_free_alloc_boundary"] = True
            p["alloc_reuse_boundary"] = "release_same_cycle_not_reused"
        elif any_alloc and ctx.new_slots_idx and (
            set(ctx.new_slots_idx) & self._freed_last_edge
        ):
            p["gate_free_alloc_boundary"] = True
            p["alloc_reuse_boundary"] = "reused_next_cycle"

        self.cov.sample_alloc(p)

    # -- FG-STATE ---------------------------------------------------------
    def _sample_state(self, ctx: "_CycleContext") -> None:
        old = ctx.old_slots
        new = ctx.new_slots
        comb = ctx.comb

        pending = self._pending_txdat_free
        self._pending_txdat_free = None
        if pending is not None:
            pending_slot, pending_count = pending
            if not ctx.post_mem[pending_slot].valid:
                p = self._blank("state")
                p["gate_txdat_hs"] = True
                p["txdat_hs_slot_effect"] = "freed_when_other_ready"
                self.cov.sample_state(p)
                tp = self._blank("txdat")
                tp["txdat_candidate_count"] = pending_count
                tp["gate_txdat_hs_event"] = True
                tp["txdat_hs_effect"] = "freed_next_when_other_ready"
                self.cov.sample_txdat(tp)

        # txreq real handshake.
        real_hs = bool(
            comb["true_handshake"]
            and ctx.pre_comb.txreq["valid"]
            and comb["txreq_chosen"] is not None
        )
        if real_hs:
            chosen = comb["txreq_chosen"]
            o, n = old[chosen], new[chosen]
            if o.task["chiOpcode"] == OPCODE_0X1D:
                still_there = bool(ctx.post_mem[chosen].valid)
                no_longer_selected = not _txreq_matches_task(
                    ctx.post.txreq, o.task
                )
                if still_there and n.s_issue_req == 1 and no_longer_selected:
                    p = self._blank("state")
                    p["gate_txreq_real_hs"] = True
                    p["txreq_hs_slot_effect"] = "opcode_1d_kept"
                    self.cov.sample_state(p)
            elif not ctx.post_mem[chosen].valid:
                p = self._blank("state")
                p["gate_txreq_real_hs"] = True
                p["txreq_hs_slot_effect"] = "non_1d_freed_next"
                self.cov.sample_state(p)

        # urgentRead direct handshake leaves buffered slots untouched.
        urgent_hs = bool(
            comb["urgent_direct"]
            and ctx.txreq_ready
            and _urgent_payload_matches(ctx.pre_comb.txreq, ctx.ur)
        )
        if urgent_hs:
            buffered_unchanged = all(
                (o.valid, o.s_issue_req, o.s_issue_dat, o.w_dat_rsp, o.w_dbid, o.w_comp)
                == (n.valid, n.s_issue_req, n.s_issue_dat, n.w_dat_rsp, n.w_dbid, n.w_comp)
                for o, n in zip(old, new)
            )
            if buffered_unchanged and ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                p = self._blank("state")
                p["gate_urgent_real_hs"] = True
                p["urgent_txreq_slot_effect"] = "buffered_slot_state_unchanged"
                self.cov.sample_state(p)
                if comb["txreq_has_valid"]:
                    p2 = self._blank("state")
                    p2["gate_free_other_event"] = True
                    p2["free_other_path"] = "urgent_hs_does_not_free"
                    self.cov.sample_state(p2)

        # Reallocation after an earlier release resets the slot state.
        for i in ctx.new_slots_idx:
            if i not in self._slot_freed:
                continue
            o = old[i]
            n = new[i]
            if i == ctx.s6_obs_slot:
                fresh = (
                    n.s_issue_req == 0
                    and n.s_issue_dat == 0
                    and n.w_dat_rsp == 1
                    and n.w_dbid == 0
                    and n.w_comp == 0
                    and n.beat_valids == 0b11
                )
            else:
                state = ctx.s4["state"]
                fresh = (
                    n.s_issue_req == 0
                    and n.s_issue_dat == int(state["s_issueDat"])
                    and n.w_dat_rsp == int(state["w_datRsp"])
                    and n.w_dbid == int(state["w_dbid"])
                    and n.w_comp == int(state["w_comp"])
                    and n.beat_valids == 0
                )
            if fresh:
                p = self._blank("state")
                p["gate_realloc_event"] = True
                p["realloc_after_release"] = "state_reset_on_realloc"
                self.cov.sample_state(p)

        # txdat handshake effect.
        txdat_hs = bool(
            ctx.txdat_ready and ctx.pre_comb.txdat["valid"] and comb["txdat_chosen"] is not None
        )
        if txdat_hs:
            chosen = comb["txdat_chosen"]
            o = old[chosen]
            n = new[chosen]
            no_repeat = not _txdat_matches_slot(ctx.post.txdat, o)
            if no_repeat and n.s_issue_dat == 1:
                p = self._blank("state")
                p["gate_txdat_hs"] = True
                p["txdat_hs_slot_effect"] = "issuedat_set_no_repeat"
                self.cov.sample_state(p)
            other_ready = bool(
                o.s_issue_req and o.w_dbid and o.w_comp and o.w_dat_rsp
            )
            if not ctx.post_mem[chosen].valid:
                p = self._blank("state")
                p["gate_txdat_hs"] = True
                p["txdat_hs_slot_effect"] = "freed_when_other_ready"
                self.cov.sample_state(p)
            elif other_ready:
                self._pending_txdat_free = (
                    chosen,
                    _txdat_candidate_count(old),
                )
            else:
                p = self._blank("state")
                p["gate_txdat_hs"] = True
                p["txdat_hs_slot_effect"] = "stays_when_not_all_ready"
                self.cov.sample_state(p)

        # s_issueDat qualification boundary.
        qual_base = [
            i
            for i, s in enumerate(old)
            if s.valid
            and s.w_dat_rsp
            and s.task["chiOpcode"] == OPCODE_0X1D
            and s.s_issue_req
            and s.w_dbid
        ]
        eligible = [i for i in qual_base if not old[i].s_issue_dat]
        excluded = [i for i in qual_base if old[i].s_issue_dat]
        if eligible and ctx.pre_comb.txdat["valid"] and comb["txdat_chosen"] in eligible:
            p = self._blank("state")
            p["gate_txdat_qualifier_event"] = True
            p["s_issuedat_qualification"] = "candidate_when_not_issuedat"
            self.cov.sample_state(p)
        for i in excluded:
            if not _txdat_matches_slot(ctx.pre_comb.txdat, old[i]):
                p = self._blank("state")
                p["gate_txdat_qualifier_event"] = True
                p["s_issuedat_qualification"] = "excluded_when_issuedat"
                self.cov.sample_state(p)

        # w_datRsp transition sources.
        for i in ctx.new_slots_idx:
            if i == ctx.s6_obs_slot and int(ctx.post_mem[i].w_datRsp) == 1:
                p = self._blank("state")
                p["gate_wdatrsp_event"] = True
                p["wdatrsp_source"] = "s6_alloc_sets_one"
                self.cov.sample_state(p)
            elif i == ctx.s4_obs_slot:
                want = int(ctx.s4["state"]["w_datRsp"])
                if int(ctx.post_mem[i].w_datRsp) == want:
                    p = self._blank("state")
                    p["gate_wdatrsp_event"] = True
                    p["wdatrsp_source"] = "s4_alloc_one" if want else "s4_alloc_zero"
                    self.cov.sample_state(p)
        if comb["rn_rxdat_hit"] and comb["rn_rxdat_idx"] is not None:
            idx = comb["rn_rxdat_idx"]
            if (int(ctx.rn["resp"]) >> 2) & 1:
                o = old[idx]
                n = new[idx]
                post_w = int(ctx.post_mem[idx].w_datRsp)
                if post_w == 1:
                    p = self._blank("state")
                    p["gate_wdatrsp_event"] = True
                    p["wdatrsp_source"] = "rnrxdat_both_beats_sets_one"
                    self.cov.sample_state(p)
                elif o.beat_valids == 0:
                    p = self._blank("state")
                    p["gate_wdatrsp_event"] = True
                    p["wdatrsp_source"] = "rnrxdat_single_beat_keeps_zero"
                    self.cov.sample_state(p)
                elif (o.beat_valids & (1 << ((int(ctx.rn["dataID"]) >> 1) & 1))) and post_w == 0:
                    p = self._blank("state")
                    p["gate_wdatrsp_event"] = True
                    p["wdatrsp_source"] = "rnrxdat_dup_same_beat_keeps_zero"
                    self.cov.sample_state(p)

        # w_dbid / w_comp sources.
        for i in ctx.new_slots_idx:
            if i == ctx.s6_obs_slot:
                n = new[i]
                if n.w_dbid == 0:
                    p = self._blank("state")
                    p["gate_wdbid_event"] = True
                    p["wdbid_source"] = "s6_init_zero"
                    self.cov.sample_state(p)
                if n.w_comp == 0:
                    p = self._blank("state")
                    p["gate_wcomp_event"] = True
                    p["wcomp_source"] = "s6_init_zero"
                    self.cov.sample_state(p)
            elif i == ctx.s4_obs_slot:
                state = ctx.s4["state"]
                p = self._blank("state")
                p["gate_wdbid_event"] = True
                p["wdbid_source"] = "s4_init_one" if state["w_dbid"] else "s4_init_zero"
                self.cov.sample_state(p)
                p = self._blank("state")
                p["gate_wcomp_event"] = True
                p["wcomp_source"] = "s4_init_one" if state["w_comp"] else "s4_init_zero"
                self.cov.sample_state(p)
        if comb["sn_hit"] and comb["sn_idx"] is not None:
            idx = comb["sn_idx"]
            opcode = int(ctx.sn["opcode"])
            n = new[idx]
            if opcode == OPCODE_0X05:
                wdbid_bin, wcomp_bin = "sn_05_sets_one", "sn_05_sets_one"
            elif opcode == OPCODE_0X06:
                wdbid_bin, wcomp_bin = "sn_06_sets_one", "sn_06_keeps_zero"
            elif opcode == OPCODE_0X04:
                wdbid_bin, wcomp_bin = "sn_04_keeps_zero", "sn_04_sets_one"
            else:
                wdbid_bin, wcomp_bin = "sn_other_keeps_zero", "sn_other_keeps_zero"
            # Confirm the inferred w_dbid/w_comp through observable state:
            # a 0x1D slot that is issued, has data response and is not yet
            # issued on txdat is a txdat candidate iff w_dbid is set.
            observable = (
                old[idx].valid
                and old[idx].w_dat_rsp
                and old[idx].s_issue_req
                and not old[idx].s_issue_dat
            )
            txdat_ok = True
            if observable and n.w_dbid == 1:
                txdat_ok = _txdat_matches_slot(ctx.post.txdat, n)
            elif observable and n.w_dbid == 0:
                txdat_ok = not _txdat_matches_slot(ctx.post.txdat, n)
            wdbid_expected = (
                1
                if opcode in (OPCODE_0X05, OPCODE_0X06)
                else int(old[idx].w_dbid)
            )
            wcomp_expected = (
                1
                if opcode in (OPCODE_0X05, OPCODE_0X04)
                else int(old[idx].w_comp)
            )
            if txdat_ok and n.w_dbid == wdbid_expected:
                p = self._blank("state")
                p["gate_wdbid_event"] = True
                p["wdbid_source"] = wdbid_bin
                self.cov.sample_state(p)
            if n.w_comp == wcomp_expected:
                p = self._blank("state")
                p["gate_wcomp_event"] = True
                p["wcomp_source"] = wcomp_bin
                self.cov.sample_state(p)

        # 0x1D completion / retention / arbitration clearing.
        for i in ctx.released_idx:
            o = old[i]
            if o.task["chiOpcode"] != OPCODE_0X1D:
                continue
            completion = bool(
                o.s_issue_req and o.s_issue_dat and o.w_dbid and o.w_comp and o.w_dat_rsp
            )
            rxrsp_match = bool(comb["rn_rxrsp_hit"] and comb["rn_rxrsp_idx"] == i)
            rxdat_err = bool(
                comb["rn_rxdat_hit"]
                and comb["rn_rxdat_idx"] == i
                and not ((int(ctx.rn["resp"]) >> 2) & 1)
            )
            if completion:
                p = self._blank("state")
                p["gate_free_0x1d_completion_event"] = True
                p["free_0x1d_completion"] = "five_conditions_complete"
                self.cov.sample_state(p)
            if rxrsp_match:
                p = self._blank("state")
                p["gate_free_0x1d_completion_event"] = True
                p["free_0x1d_completion"] = "rnrxrsp_match"
                self.cov.sample_state(p)
            if rxdat_err:
                p = self._blank("state")
                p["gate_free_0x1d_completion_event"] = True
                p["free_0x1d_completion"] = "rnrxdat_error_resp0"
                self.cov.sample_state(p)
            # Freed 0x1D slot disappears from both arbiters.
            p = self._blank("state")
            p["gate_freed_0x1d_event"] = True
            if not _txreq_matches_task(ctx.post.txreq, o.task):
                p["free_0x1d_arb_cleared"] = "absent_from_txreq"
                self.cov.sample_state(p)
            if not _txdat_matches_slot(ctx.post.txdat, o):
                p2 = self._blank("state")
                p2["gate_freed_0x1d_event"] = True
                p2["free_0x1d_arb_cleared"] = "absent_from_txdat"
                self.cov.sample_state(p2)

        for i, o in enumerate(old):
            if not o.valid or o.task["chiOpcode"] != OPCODE_0X1D:
                continue
            if not ctx.post_mem[i].valid:
                continue
            conds = sum(
                int(x)
                for x in (
                    o.s_issue_req,
                    o.s_issue_dat,
                    o.w_dbid,
                    o.w_comp,
                    o.w_dat_rsp,
                )
            )
            released = (
                comb["rn_rxrsp_hit"] and comb["rn_rxrsp_idx"] == i
            ) or (
                comb["rn_rxdat_hit"]
                and comb["rn_rxdat_idx"] == i
                and not ((int(ctx.rn["resp"]) >> 2) & 1)
            )
            if 0 < conds < 5 and not released:
                p = self._blank("state")
                p["gate_free_0x1d_retention_event"] = True
                p["free_0x1d_retention"] = "partial_conditions_stay"
                self.cov.sample_state(p)

        if ctx.rnr["valid"] and not comb["rn_rxrsp_hit"]:
            if ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                p = self._blank("state")
                p["gate_free_0x1d_retention_event"] = True
                p["free_0x1d_retention"] = "rnrxrsp_nomatch_no_effect"
                self.cov.sample_state(p)
        if (
            ctx.rn["valid"]
            and not ((int(ctx.rn["resp"]) >> 2) & 1)
            and not comb["rn_rxdat_hit"]
        ):
            if ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                p = self._blank("state")
                p["gate_free_0x1d_retention_event"] = True
                p["free_0x1d_retention"] = "rnrxdat_error_nomatch_no_effect"
                self.cov.sample_state(p)
        if ctx.released_idx and (ctx.s6["valid"] or ctx.s4["valid"]):
            if all(i not in ctx.new_slots_idx for i in ctx.released_idx):
                p = self._blank("state")
                p["gate_free_0x1d_retention_event"] = True
                p["free_0x1d_retention"] = "same_cycle_release_not_reallocated"
                self.cov.sample_state(p)

        # Non-0x1D lifecycle paths.
        if ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
            non1d_rxdat = [
                i
                for i, s in enumerate(old)
                if s.valid
                and s.task["chiOpcode"] != OPCODE_0X1D
                and s.task["reqID"] == int(ctx.rn["txnID"])
            ]
            if ctx.rn["valid"] and non1d_rxdat and not comb["rn_rxdat_hit"]:
                p = self._blank("state")
                p["gate_free_other_event"] = True
                p["free_other_path"] = "rnrxdat_no_effect"
                self.cov.sample_state(p)
            non1d_rxrsp = [
                i
                for i, s in enumerate(old)
                if s.valid
                and s.task["chiOpcode"] != OPCODE_0X1D
                and s.task["reqID"] == int(ctx.rnr["txnID"])
            ]
            if ctx.rnr["valid"] and non1d_rxrsp and not comb["rn_rxrsp_hit"]:
                p = self._blank("state")
                p["gate_free_other_event"] = True
                p["free_other_path"] = "rnrxrsp_no_effect"
                self.cov.sample_state(p)
        for i, s in enumerate(old):
            if (
                s.valid
                and s.task["chiOpcode"] != OPCODE_0X1D
                and s.w_dat_rsp
                and s.w_dbid
                and not s.s_issue_dat
            ):
                if not _txdat_matches_slot(ctx.pre_comb.txdat, s):
                    p = self._blank("state")
                    p["gate_free_other_event"] = True
                    p["free_other_path"] = "no_txdat_candidate"
                    self.cov.sample_state(p)
        if (
            real_hs
            and comb["txreq_chosen"] is not None
            and old[comb["txreq_chosen"]].task["chiOpcode"] != OPCODE_0X1D
            and not ctx.post_mem[comb["txreq_chosen"]].valid
        ):
            p = self._blank("state")
            p["gate_free_other_event"] = True
            p["free_other_path"] = "txreq_real_hs_frees"
            self.cov.sample_state(p)

    # -- FG-TXREQ ---------------------------------------------------------
    def _sample_txreq(self, ctx: "_CycleContext") -> None:
        old = ctx.old_slots
        comb = ctx.comb
        p = self._blank("txreq")
        cand = [
            i
            for i, s in enumerate(old)
            if s.valid and s.w_dat_rsp and not s.s_issue_req
        ]
        p["txreq_candidate_count"] = (
            "no_candidate"
            if len(cand) == 0
            else "single_candidate"
            if len(cand) == 1
            else "multi_candidate"
        )

        urgent_direct = bool(comb["urgent_direct"])
        arb_selected = bool(
            ctx.pre_comb.txreq["valid"] and not urgent_direct and comb["txreq_chosen"] is not None
        )
        chosen = comb["txreq_chosen"]
        payload_match = bool(
            arb_selected and _txreq_matches_task(ctx.pre_comb.txreq, old[chosen].task)
        )
        if arb_selected and payload_match:
            p["gate_arb_selected_event"] = True
            p["txreq_selected_slot"] = "slot_0" if chosen == 0 else "slot_nonzero"
            p["gate_arb_payload_event"] = True
            p["txreq_payload_profile"] = "fields_match_selected_slot"
            if len(cand) >= 2:
                p["gate_arb_rotation_event"] = True
                if ctx.txreq_last_before is None:
                    p["txreq_arb_rotation"] = (
                        "first_after_reset_lowest"
                        if chosen == min(cand)
                        else UNSET
                    )
                elif chosen != ctx.txreq_last_before:
                    p["txreq_arb_rotation"] = "subsequent_rotates"
                if (
                    ctx.txreq_ready == 0
                    and ctx.txreq_last_before is not None
                    and chosen != ctx.txreq_last_before
                ):
                    p["gate_ready0_advance_event"] = True
                    p["txreq_ready0_advance"] = "advanced_while_ready0"
        # Ready=0 stability diagnostic (weight 0).
        if ctx.pre_comb.txreq["valid"] and ctx.txreq_ready == 0:
            if self._prev_txreq_ready0 is not None:
                p["gate_ready0_stability_event"] = True
                p["txreq_ready0_stability_diag"] = (
                    "held_stable"
                    if dict(ctx.pre_comb.txreq) == self._prev_txreq_ready0
                    else "changed_while_ready0"
                )

        # urgentRead ready mode.
        ready_obs = int(ctx.pre_comb.urgent_read_ready)
        if not ctx.ur["valid"]:
            if ready_obs == ctx.txreq_ready:
                p["gate_urgent_ready_event"] = True
                p["urgent_ready_mode"] = (
                    "idle_txreq_ready1" if ctx.txreq_ready else "idle_txreq_ready0"
                )
        elif comb["bypass_ur"] and comb["bypass_s4"]:
            if ready_obs == 0:
                p["gate_urgent_ready_event"] = True
                p["urgent_ready_mode"] = "bypass_ur_bypass_s4_ready0"
        elif comb["bypass_ur"]:
            if ready_obs == 1:
                p["gate_urgent_ready_event"] = True
                p["urgent_ready_mode"] = "bypass_ur_ready1"
        else:
            if ready_obs == ctx.txreq_ready:
                p["gate_urgent_ready_event"] = True
                p["urgent_ready_mode"] = (
                    "direct_txreq_ready1" if ctx.txreq_ready else "direct_txreq_ready0"
                )

        urgent_on_txreq = bool(
            urgent_direct
            and ctx.pre_comb.txreq["valid"]
            and _urgent_payload_matches(ctx.pre_comb.txreq, ctx.ur)
        )
        if urgent_on_txreq:
            p["gate_urgent_override_event"] = True
            p["urgent_txreq_override"] = (
                "over_buffer_candidate" if comb["txreq_has_valid"] else "no_buffer_candidate"
            )
            p["gate_urgent_direct_payload_event"] = True
            p["urgent_field_passthrough"] = "fields_passthrough"
            tx = ctx.pre_comb.txreq
            fixed = (
                int(tx["chiOpcode"]) == OPCODE_0X04
                and int(tx["size"]) == S4_FIXED_SIZE
                and int(tx["allowRetry"]) == 1
                and int(tx["order"]) == 0
                and int(tx["expCompAck"]) == 0
                and int(tx["memAttr_allocate"]) == 0
                and int(tx["memAttr_cacheable"]) == 0
                and int(tx["memAttr_device"]) == 0
                and int(tx["memAttr_ewa"]) == 0
                and int(tx["snpAttr"]) == 0
            )
            p["urgent_fixed_encoding"] = (
                "fixed_0x04_size6_allowretry1" if fixed else UNSET
            )
            if ctx.txreq_ready and comb["txreq_has_valid"]:
                unchanged = all(
                    (o.valid, o.s_issue_req, o.s_issue_dat)
                    == (n.valid, n.s_issue_req, n.s_issue_dat)
                    for o, n in zip(old, ctx.new_slots)
                )
                if unchanged and ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                    p["gate_urgent_no_side_effect_event"] = True
                    p["urgent_no_slot_side_effect"] = "no_slot_side_effect"

        self.cov.sample_txreq(p)

        # respInfo blocking cases (may contribute several bins on one edge).
        self._sample_respinfo_block(ctx)

    def _sample_respinfo_block(self, ctx: "_CycleContext") -> None:
        comb = ctx.comb
        old = ctx.old_slots
        entries = [
            ctx.inputs["resp_info"][f"m{i}"] for i in range(SLOT_COUNT)
        ]
        block_entries = [
            e
            for e in entries
            if e["valid"]
            and not e["w_compdata"]
            and e["w_snpRsp"]
            and int(e["opcode"]) in BLOCK_OPCODES
        ]
        chosen = comb["txreq_chosen"]
        sel_slot = old[chosen] if chosen is not None else None
        sel_opcode = sel_slot.task["chiOpcode"] if sel_slot is not None else None
        sel_reqid = sel_slot.task["reqID"] if sel_slot is not None else None
        matching_entry = any(int(e["reqID"]) == int(sel_reqid) for e in block_entries) if sel_slot is not None else False
        urgent_direct = bool(comb["urgent_direct"])
        urgent_on_txreq = bool(
            urgent_direct
            and ctx.pre_comb.txreq["valid"]
            and _urgent_payload_matches(ctx.pre_comb.txreq, ctx.ur)
        )

        def emit(case: str) -> None:
            p = self._blank("txreq")
            p["txreq_candidate_count"] = (
                "no_candidate"
                if not comb["txreq_has_valid"]
                else "single_candidate"
                if sum(comb["txreq_valids"]) == 1
                else "multi_candidate"
            )
            p["gate_respinfo_block_event"] = True
            p["respinfo_block_case"] = case
            self.cov.sample_txreq(p)

        if (
            comb["txreq_blocked"]
            and comb["txreq_has_valid"]
            and not urgent_direct
            and not ctx.pre_comb.txreq["valid"]
            and sel_opcode == OPCODE_0X1D
        ):
            emit("matched_0x1d_blocked")
        if (
            block_entries
            and comb["txreq_has_valid"]
            and not comb["txreq_blocked"]
            and not urgent_direct
            and ctx.pre_comb.txreq["valid"]
            and sel_opcode == OPCODE_0X1D
        ):
            emit("mismatch_not_blocked")
        if (
            block_entries
            and comb["txreq_has_valid"]
            and not urgent_direct
            and ctx.pre_comb.txreq["valid"]
            and sel_opcode is not None
            and sel_opcode != OPCODE_0X1D
            and matching_entry
        ):
            emit("non_1d_selected_not_blocked")
        prev_blocked, prev_chosen = self._prev_blocked
        if prev_blocked and comb["txreq_has_valid"] and chosen is not None and chosen != prev_chosen:
            emit("blocked_cycle_arb_advanced")
        if (
            prev_blocked
            and comb["txreq_has_valid"]
            and not comb["txreq_blocked"]
            and not urgent_direct
            and ctx.pre_comb.txreq["valid"]
        ):
            emit("unblocked_recovers")
        if urgent_on_txreq and block_entries:
            emit("urgent_unblocked_while_respinfo_active")

    # -- FG-TXDAT ---------------------------------------------------------
    def _sample_txdat(self, ctx: "_CycleContext") -> None:
        old = ctx.old_slots
        comb = ctx.comb
        p = self._blank("txdat")
        eligible = [
            i
            for i, s in enumerate(old)
            if s.valid
            and s.w_dat_rsp
            and s.task["chiOpcode"] == OPCODE_0X1D
            and s.s_issue_req
            and s.w_dbid
            and not s.s_issue_dat
        ]
        p["txdat_candidate_count"] = (
            "no_candidate"
            if len(eligible) == 0
            else "single_candidate"
            if len(eligible) == 1
            else "multi_candidate"
        )

        chosen = comb["txdat_chosen"]
        payload_ok = bool(
            ctx.pre_comb.txdat["valid"]
            and chosen is not None
            and _txdat_matches_slot(ctx.pre_comb.txdat, old[chosen])
        )

        # Candidate filter boundaries.
        filter_cases: list[tuple[str, int, bool]] = []
        for i, s in enumerate(old):
            base = s.valid and s.w_dat_rsp and s.task["chiOpcode"] == OPCODE_0X1D
            if base and s.s_issue_req and s.w_dbid and not s.s_issue_dat:
                if i == chosen and payload_ok:
                    filter_cases.append(("eligible_all_conditions", i, True))
            elif (
                s.valid
                and s.w_dat_rsp
                and s.task["chiOpcode"] == OPCODE_0X1D
                and not s.s_issue_req
                and s.w_dbid
                and not s.s_issue_dat
            ):
                filter_cases.append(("ineligible_missing_issue_req", i, False))
            elif (
                s.valid
                and s.w_dat_rsp
                and s.task["chiOpcode"] == OPCODE_0X1D
                and s.s_issue_req
                and not s.w_dbid
                and not s.s_issue_dat
            ):
                filter_cases.append(("ineligible_missing_w_dbid", i, False))
            elif (
                s.valid
                and s.w_dat_rsp
                and s.task["chiOpcode"] == OPCODE_0X1D
                and s.s_issue_req
                and s.w_dbid
                and s.s_issue_dat
            ):
                filter_cases.append(("ineligible_already_issuedat", i, False))
            elif (
                s.valid
                and not s.w_dat_rsp
                and s.task["chiOpcode"] == OPCODE_0X1D
                and s.w_dbid
                and not s.s_issue_dat
            ):
                filter_cases.append(("ineligible_missing_w_datrsp", i, False))
            elif (
                s.valid
                and s.w_dat_rsp
                and s.task["chiOpcode"] != OPCODE_0X1D
                and s.w_dbid
                and not s.s_issue_dat
            ):
                filter_cases.append(("ineligible_non_1d", i, False))
        for case, i, positive in filter_cases:
            if positive or not _txdat_matches_slot(ctx.pre_comb.txdat, old[i]):
                fp = self._blank("txdat")
                fp["txdat_candidate_count"] = p["txdat_candidate_count"]
                fp["gate_txdat_filter_event"] = True
                fp["txdat_candidate_filter"] = case
                self.cov.sample_txdat(fp)

        # Selection / rotation / payload.
        if payload_ok:
            p["gate_txdat_selection_event"] = True
            p["gate_txdat_payload_event"] = True
            p["txdat_payload_profile"] = "fields_and_data_match_selected_slot"
            if len(eligible) >= 2:
                if ctx.txdat_last_before is None:
                    p["txdat_arb_selection"] = (
                        "first_after_reset_lowest"
                        if chosen == min(eligible)
                        else UNSET
                    )
                elif chosen != ctx.txdat_last_before:
                    p["txdat_arb_selection"] = "rotates_after_handshake"
            if ctx.txdat_ready == 0 and self._prev_txdat_ready0 is not None:
                if dict(ctx.pre_comb.txdat) == self._prev_txdat_ready0:
                    p["gate_txdat_ready0_hold_event"] = True
                    p["txdat_ready0_hold"] = "selection_held"
            if ctx.txdat_ready == 1:
                p["gate_txdat_hs_event"] = True
                no_repeat = not _txdat_matches_slot(ctx.post.txdat, old[chosen])
                if no_repeat and ctx.new_slots[chosen].s_issue_dat == 1:
                    p["txdat_hs_effect"] = "no_repeat_next"
                other_ready = bool(
                    old[chosen].s_issue_req
                    and old[chosen].w_dbid
                    and old[chosen].w_comp
                    and old[chosen].w_dat_rsp
                )
                if not ctx.post_mem[chosen].valid:
                    if p["txdat_hs_effect"] == UNSET:
                        p["txdat_hs_effect"] = "freed_next_when_other_ready"
                    else:
                        extra = self._blank("txdat")
                        extra["txdat_candidate_count"] = p["txdat_candidate_count"]
                        extra["gate_txdat_hs_event"] = True
                        extra["txdat_hs_effect"] = "freed_next_when_other_ready"
                        self.cov.sample_txdat(extra)
                elif other_ready:
                    self._pending_txdat_free = (
                        chosen,
                        p["txdat_candidate_count"],
                    )
                else:
                    if p["txdat_hs_effect"] == UNSET:
                        p["txdat_hs_effect"] = "stays_next_when_not_ready"
                    else:
                        extra = self._blank("txdat")
                        extra["txdat_candidate_count"] = p["txdat_candidate_count"]
                        extra["gate_txdat_hs_event"] = True
                        extra["txdat_hs_effect"] = "stays_next_when_not_ready"
                        self.cov.sample_txdat(extra)
            if ctx.txdat_ready == 0:
                same_after = _txdat_matches_slot(ctx.post.txdat, old[chosen])
                if same_after and ctx.new_slots[chosen].s_issue_dat == 0:
                    p["gate_txdat_ready0_no_hs_event"] = True
                    p["txdat_ready0_no_hs"] = "no_handshake_no_issuedat_change"

        self.cov.sample_txdat(p)

        # rnRxdat beat routing observed later on txdat.
        if payload_ok and chosen is not None and chosen in self._slot_beat_data:
            recorded = self._slot_beat_data[chosen]
            if 0 in recorded and int(ctx.pre_comb.txdat["data_0"]) == recorded[0]:
                self.cov.sample_resp(self._resp_with_beatmap("dataid0_maps_data0"))
            if 1 in recorded and int(ctx.pre_comb.txdat["data_1"]) == recorded[1]:
                self.cov.sample_resp(self._resp_with_beatmap("dataid1_maps_data1"))

    def _resp_with_beatmap(self, value: str) -> dict[str, Any]:
        p = self._blank("resp")
        p["gate_rnrxdat_beats_event"] = True
        p["rnrxdat_beat_map"] = value
        return p

    # -- FG-RESP ----------------------------------------------------------
    def _sample_resp(self, ctx: "_CycleContext") -> None:
        old = ctx.old_slots
        new = ctx.new_slots
        comb = ctx.comb
        sn = ctx.sn
        rn = ctx.rn
        rnr = ctx.rnr

        if sn["valid"] and comb["sn_hit"] and comb["sn_idx"] is not None:
            idx = comb["sn_idx"]
            opcode = int(sn["opcode"])
            op_bin = (
                "op_05"
                if opcode == OPCODE_0X05
                else "op_06"
                if opcode == OPCODE_0X06
                else "op_04"
                if opcode == OPCODE_0X04
                else "op_other"
            )
            n = new[idx]
            if old[idx].s_issue_dat:
                outcome = (
                    "txdat_already_issued"
                    if not _txdat_matches_slot(ctx.post.txdat, n)
                    else UNSET
                )
            elif opcode in (OPCODE_0X05, OPCODE_0X06):
                observable = bool(
                    _txdat_matches_slot(ctx.post.txdat, n)
                    if old[idx].w_dat_rsp
                    else n.w_dbid == 1
                )
                outcome = "enters_txdat_after_dbid" if observable else UNSET
            else:
                outcome = (
                    "no_txdat_without_dbid"
                    if not _txdat_matches_slot(ctx.post.txdat, n)
                    else UNSET
                )
            p = self._blank("resp")
            p["gate_sn_rxrsp_matched_event"] = True
            p["sn_rxrsp_match_opcode"] = op_bin
            p["sn_rxrsp_txdat_outcome"] = outcome
            self.cov.sample_resp(p)
        elif sn["valid"] and not comb["sn_hit"]:
            unchanged = ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts()
            txnid_mismatch = any(
                s.valid and s.s_issue_req and s.task["reqID"] != int(sn["txnID"])
                for s in old
            )
            non_issue_req = any(
                s.valid and not s.s_issue_req and s.task["reqID"] == int(sn["txnID"])
                for s in old
            )
            if unchanged and txnid_mismatch:
                p = self._blank("resp")
                p["gate_sn_rxrsp_nomatch_event"] = True
                p["sn_rxrsp_nomatch"] = "txnid_mismatch"
                self.cov.sample_resp(p)
            if unchanged and non_issue_req:
                p = self._blank("resp")
                p["gate_sn_rxrsp_nomatch_event"] = True
                p["sn_rxrsp_nomatch"] = "non_issue_req_slot"
                self.cov.sample_resp(p)

        if rn["valid"]:
            if not comb["rn_rxdat_hit"]:
                if ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                    p = self._blank("resp")
                    p["gate_rnrxdat_event"] = True
                    p["rnrxdat_beat_case"] = "nomatch_no_effect"
                    self.cov.sample_resp(p)
            else:
                idx = comb["rn_rxdat_idx"]
                resp = int(rn["resp"])
                if not ((resp >> 2) & 1):
                    if not ctx.post_mem[idx].valid:
                        p = self._blank("resp")
                        p["gate_rnrxdat_event"] = True
                        p["rnrxdat_beat_case"] = "error_resp0_frees"
                        self.cov.sample_resp(p)
                else:
                    beat = (int(rn["dataID"]) >> 1) & 1
                    o = old[idx]
                    n = new[idx]
                    post_w = int(ctx.post_mem[idx].w_datRsp)
                    case = None
                    if o.beat_valids == 0b11:
                        case = None
                    elif o.beat_valids & (1 << beat):
                        case = (
                            "duplicate_same_beat_keeps_zero" if post_w == 0 else None
                        )
                    elif n.beat_valids == 0b11 and post_w == 1:
                        if o.beat_valids == 0b01 and beat == 1:
                            case = "both_beats_inorder_sets_one"
                        elif o.beat_valids == 0b10 and beat == 0:
                            case = "both_beats_reverse_sets_one"
                    elif post_w == 0:
                        case = (
                            "beat0_single_keeps_zero"
                            if beat == 0
                            else "beat1_single_keeps_zero"
                        )
                    if case is not None:
                        p = self._blank("resp")
                        p["gate_rnrxdat_event"] = True
                        p["rnrxdat_beat_case"] = case
                        self.cov.sample_resp(p)
                    recorded = self._slot_beat_data.setdefault(idx, {})
                    recorded[beat] = int(rn["data"])
        if rnr["valid"]:
            if comb["rn_rxrsp_hit"] and comb["rn_rxrsp_idx"] is not None:
                idx = comb["rn_rxrsp_idx"]
                if not ctx.post_mem[idx].valid:
                    p = self._blank("resp")
                    p["gate_rnrxrsp_event"] = True
                    p["rnrxrsp_case"] = "match_frees_next"
                    self.cov.sample_resp(p)
            elif ctx.pre_comb.mem_info_dicts() == ctx.post.mem_info_dicts():
                reqid = int(rnr["txnID"])
                any_match = any(
                    s.valid and s.task["reqID"] == reqid for s in old
                )
                wdatrsp1 = any(
                    s.valid
                    and s.task["reqID"] == reqid
                    and s.task["chiOpcode"] == OPCODE_0X1D
                    and s.w_dat_rsp == 1
                    for s in old
                )
                non1d = any(
                    s.valid
                    and s.task["reqID"] == reqid
                    and s.w_dat_rsp == 0
                    and s.task["chiOpcode"] != OPCODE_0X1D
                    for s in old
                )
                if not any_match:
                    p = self._blank("resp")
                    p["gate_rnrxrsp_event"] = True
                    p["rnrxrsp_case"] = "nomatch_no_effect"
                    self.cov.sample_resp(p)
                if wdatrsp1:
                    p = self._blank("resp")
                    p["gate_rnrxrsp_event"] = True
                    p["rnrxrsp_case"] = "wdatrsp1_predicate_no_effect"
                    self.cov.sample_resp(p)
                if non1d:
                    p = self._blank("resp")
                    p["gate_rnrxrsp_event"] = True
                    p["rnrxrsp_case"] = "non_1d_predicate_no_effect"
                    self.cov.sample_resp(p)

    # -- FG-BYPASS --------------------------------------------------------
    def _sample_bypass(self, ctx: "_CycleContext") -> None:
        old = ctx.old_slots
        ur = ctx.ur
        s4 = ctx.s4
        s6 = ctx.s6
        comb = ctx.comb
        n_valid = ctx.n_valid
        ur_key = (int(ur["tag"]), int(ur["set"]))
        ur_conflict_slots = [
            i
            for i, s in enumerate(old)
            if s.valid and s.task["chiOpcode"] == OPCODE_0X1D and (s.task["tag"], s.task["set"]) == ur_key
        ]
        s6_ur_conflict = bool(
            ur["valid"]
            and s6["valid"]
            and int(s6["task"]["chiOpcode"]) == OPCODE_0X1D
            and (int(s6["task"]["tag"]), int(s6["task"]["set"])) == ur_key
        )
        s4_key = (int(s4["task"]["tag"]), int(s4["task"]["set"]))
        s4_conflict_slots = [
            i
            for i, s in enumerate(old)
            if s.valid and s.task["chiOpcode"] == OPCODE_0X1D and (s.task["tag"], s.task["set"]) == s4_key
        ]
        s4_s6_conflict = bool(
            s4["valid"]
            and int(s4["task"]["chiOpcode"]) == OPCODE_0X04
            and s6["valid"]
            and int(s6["task"]["chiOpcode"]) == OPCODE_0X1D
            and (int(s6["task"]["tag"]), int(s6["task"]["set"])) == s4_key
        )
        bypass_ur = bool(comb["bypass_ur"])
        bypass_s4 = bool(comb["bypass_s4"])
        out_valid = bool(
            ctx.post.bypass_data_0["valid"] and ctx.post.bypass_data_1["valid"]
        )
        urgent_on_txreq = bool(
            comb["urgent_direct"]
            and ctx.pre_comb.txreq["valid"]
            and _urgent_payload_matches(ctx.pre_comb.txreq, ur)
        )

        # urgentRead trigger cases.
        if ur["valid"]:
            if bypass_ur and out_valid and not urgent_on_txreq:
                if ur_conflict_slots:
                    case = "buffered_0x1d_conflict"
                elif s6_ur_conflict and n_valid == 16:
                    case = "s6_conflict_full_buffer"
                elif s6_ur_conflict:
                    case = "same_cycle_s6_0x1d_conflict"
                else:
                    case = UNSET
                if case != UNSET:
                    p = self._blank("bypass")
                    p["gate_bypass_ur_request_event"] = True
                    p["bypass_ur_trigger"] = case
                    self.cov.sample_bypass(p)
            elif (
                not bypass_ur
                and urgent_on_txreq
                and not ctx.post.bypass_data_0["valid"]
            ):
                same_key_non1d = any(
                    s.valid
                    and s.task["chiOpcode"] != OPCODE_0X1D
                    and (s.task["tag"], s.task["set"]) == ur_key
                    for s in old
                )
                diff_key_1d = any(
                    s.valid
                    and s.task["chiOpcode"] == OPCODE_0X1D
                    and (s.task["tag"], s.task["set"]) != ur_key
                    for s in old
                )
                case = (
                    "non_1d_slot_no_conflict"
                    if same_key_non1d
                    else "diff_tagset_no_conflict"
                    if diff_key_1d
                    else "no_conflict_to_txreq"
                )
                p = self._blank("bypass")
                p["gate_bypass_ur_request_event"] = True
                p["bypass_ur_trigger"] = case
                self.cov.sample_bypass(p)

        # s4 trigger cases.
        if s4["valid"] and int(s4["task"]["chiOpcode"]) == OPCODE_0X04:
            s4_allocated = ctx.s4_obs_slot is not None
            if bypass_s4 and out_valid and not s4_allocated:
                if s4_conflict_slots:
                    diff_bank = any(
                        int(old[i].task["bank"]) != int(s4["task"]["bank"])
                        for i in s4_conflict_slots
                    )
                    case = (
                        "same_tagset_diff_bank_conflict"
                        if diff_bank
                        else "buffered_0x1d_conflict_no_alloc"
                    )
                elif s4_s6_conflict:
                    case = (
                        "s6_conflict_full_buffer"
                        if n_valid == 16
                        else "same_cycle_s6_0x1d_conflict_no_alloc"
                    )
                else:
                    case = UNSET
                if case != UNSET:
                    p = self._blank("bypass")
                    p["gate_bypass_s4_request_event"] = True
                    p["bypass_s4_trigger"] = case
                    self.cov.sample_bypass(p)
            elif not bypass_s4 and s4_allocated and not ctx.post.bypass_data_0["valid"]:
                p = self._blank("bypass")
                p["gate_bypass_s4_request_event"] = True
                p["bypass_s4_trigger"] = "no_conflict_normal_alloc"
                self.cov.sample_bypass(p)

        if out_valid:
            p = self._blank("bypass")
            p["gate_bypass_output_event"] = True
            if bypass_s4:
                owner_ok = int(ctx.post.bypass_data_0["txnID"]) == int(s4["task"]["txnID"])
                p["bypass_output_owner"] = (
                    "s4_txnid_opcode04"
                    if owner_ok and int(ctx.post.bypass_data_0["opcode"]) == BYPASS_OPCODE
                    else UNSET
                )
                source_slots = s4_conflict_slots
                source_s6 = s4_s6_conflict
                expected_txn = int(s4["task"]["txnID"])
            elif bypass_ur:
                owner_ok = int(ctx.post.bypass_data_0["txnID"]) == int(ur["txnID"])
                p["bypass_output_owner"] = (
                    "urgent_txnid_opcode04"
                    if owner_ok and int(ctx.post.bypass_data_0["opcode"]) == BYPASS_OPCODE
                    else UNSET
                )
                source_slots = ur_conflict_slots
                source_s6 = s6_ur_conflict
                expected_txn = int(ur["txnID"])
            else:
                source_slots = []
                source_s6 = False
                expected_txn = None
            if expected_txn is not None:
                p["bypass_source"] = UNSET
                if source_slots:
                    src = min(source_slots)
                    if (
                        int(ctx.post.bypass_data_0["data"]) == int(old[src].data_0)
                        and int(ctx.post.bypass_data_1["data"]) == int(old[src].data_1)
                    ):
                        p["bypass_source"] = "lowest_buffered_conflict_slot"
                elif source_s6:
                    if (
                        int(ctx.post.bypass_data_0["data"]) == int(s6["data"]["data_0"])
                        and int(ctx.post.bypass_data_1["data"]) == int(s6["data"]["data_1"])
                    ):
                        p["bypass_source"] = "same_cycle_s6_item"
                if self._prev_bypass_valid == 0:
                    p["bypass_valid_pulse"] = "single_cycle_valid"
                if (
                    int(ctx.post.bypass_data_1["dataID"]) == BYPASS_CHANNEL_1_DATA_ID
                    and "dataID" not in ctx.post.bypass_data_0
                ):
                    p["bypass_b1_dataid"] = "dataid_2_observed"
            self.cov.sample_bypass(p)

        if out_valid and bypass_ur:
            if not urgent_on_txreq:
                p = self._blank("bypass")
                p["gate_bypass_ur_output_event"] = True
                p["bypass_not_txreq"] = "not_sent_via_txreq"
                self.cov.sample_bypass(p)

        if bypass_ur and bypass_s4:
            p = self._blank("bypass")
            p["gate_bypass_priority_event"] = True
            if (
                int(ctx.post.bypass_data_0["txnID"]) == int(s4["task"]["txnID"])
                and int(ctx.post.bypass_data_0["data"]) == int(comb["bypass_data_0"])
                and int(ctx.post.bypass_data_1["data"]) == int(comb["bypass_data_1"])
            ):
                p["bypass_priority_owner"] = "s4_wins_txnid_and_data"
            if int(ctx.pre_comb.urgent_read_ready) == 0:
                p["bypass_priority_urgent_ready"] = "urgent_ready_0_when_both_bypass"
            self.cov.sample_bypass(p)

    # -- FG-MEMINFO -------------------------------------------------------
    def _sample_meminfo(self, ctx: "_CycleContext") -> None:
        p = self._blank("meminfo")
        p["gate_meminfo_stability_event"] = True
        p["meminfo_stability"] = "field_values_match"
        self.cov.sample_meminfo(p)
        if any(
            ctx.pre_mem[i].valid == ctx.post_mem[i].valid
            and ctx.pre_mem[i].set == ctx.post_mem[i].set
            and ctx.pre_mem[i].tag == ctx.post_mem[i].tag
            and ctx.pre_mem[i].opcode == ctx.post_mem[i].opcode
            and ctx.pre_mem[i].reqID == ctx.post_mem[i].reqID
            and ctx.pre_mem[i].w_datRsp == ctx.post_mem[i].w_datRsp
            for i in range(SLOT_COUNT)
        ):
            p2 = self._blank("meminfo")
            p2["gate_meminfo_stability_event"] = True
            p2["meminfo_stability"] = "untouched_slots_stable"
            self.cov.sample_meminfo(p2)

        if ctx.new_slots_idx:
            for i in ctx.new_slots_idx:
                slot = ctx.post_mem[i]
                if i == ctx.s6_obs_slot:
                    task = ctx.s6["task"]
                    want = (
                        int(task["set"]),
                        int(task["tag"]),
                        int(task["chiOpcode"]),
                        int(task["reqID"]),
                        1,
                    )
                else:
                    task = ctx.s4["task"]
                    want = (
                        int(task["set"]),
                        int(task["tag"]),
                        int(task["chiOpcode"]),
                        int(task["reqID"]),
                        int(ctx.s4["state"]["w_datRsp"]),
                    )
                if _slot_identity(slot) == want[:4] and int(slot.w_datRsp) == want[4]:
                    mp = self._blank("meminfo")
                    mp["gate_meminfo_transition_event"] = True
                    mp["meminfo_transition"] = "alloc_reflected"
                    self.cov.sample_meminfo(mp)
        for i in range(SLOT_COUNT):
            if (
                ctx.pre_mem[i].valid
                and ctx.post_mem[i].valid
                and ctx.pre_mem[i].w_datRsp == 0
                and ctx.post_mem[i].w_datRsp == 1
            ):
                mp = self._blank("meminfo")
                mp["gate_meminfo_transition_event"] = True
                mp["meminfo_transition"] = "state_wdatrsp_reflected"
                self.cov.sample_meminfo(mp)
            if ctx.pre_mem[i].valid and not ctx.post_mem[i].valid:
                mp = self._blank("meminfo")
                mp["gate_meminfo_transition_event"] = True
                mp["meminfo_transition"] = "free_clears_valid"
                self.cov.sample_meminfo(mp)

    # -- FG-RESET (post-reset behavior) -----------------------------------
    def _sample_post_reset(self, ctx: "_CycleContext") -> None:
        if ctx.new_slots_idx and not self._post_reset_realloc:
            self._post_reset_realloc = True
            self._sample_reset_case("realloc_after_reset")
        if (
            not self._post_reset_first_txreq
            and ctx.pre_comb.txreq["valid"]
            and not ctx.comb["urgent_direct"]
            and ctx.comb["txreq_chosen"] is not None
        ):
            cand = [
                i
                for i, s in enumerate(ctx.old_slots)
                if s.valid and s.w_dat_rsp and not s.s_issue_req
            ]
            self._post_reset_first_txreq = True
            if len(cand) >= 2 and ctx.comb["txreq_chosen"] == min(cand):
                self._sample_reset_case("arb_state_cleared")
        if (
            not self._post_reset_first_txdat
            and ctx.pre_comb.txdat["valid"]
            and ctx.comb["txdat_chosen"] is not None
        ):
            cand = [
                i
                for i, s in enumerate(ctx.old_slots)
                if s.valid
                and s.w_dat_rsp
                and s.task["chiOpcode"] == OPCODE_0X1D
                and s.s_issue_req
                and s.w_dbid
                and not s.s_issue_dat
            ]
            self._post_reset_first_txdat = True
            if len(cand) >= 2 and ctx.comb["txdat_chosen"] == min(cand):
                self._sample_reset_case("arb_state_cleared")


class _CycleContext:
    """Bag of per-edge observations and shadow decisions."""

    __slots__ = (
        "pre_comb",
        "post",
        "inputs",
        "old_slots",
        "new_slots",
        "comb",
        "pre_mem",
        "post_mem",
        "new_slots_idx",
        "released_idx",
        "n_valid",
        "s6",
        "s4",
        "ur",
        "sn",
        "rn",
        "rnr",
        "txreq_ready",
        "txdat_ready",
        "s6_obs_slot",
        "s4_obs_slot",
        "txreq_last_before",
        "txdat_last_before",
        "consistent",
    )

    def __init__(self, **kwargs: Any) -> None:
        for key, value in kwargs.items():
            setattr(self, key, value)
