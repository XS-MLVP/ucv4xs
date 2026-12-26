"""Runtime functional-coverage observer for the AtomicsUnit environment.

The observer consumes the per-cycle immutable snapshot/input records produced by
the real DUT monitor and driver.  It never drives the DUT and never replaces the
independent assertions in the tests: it records which legal stimulus, response
and observation classes actually occurred on the real pins.  The root fixture
enables it only for non-selftest tests after fixture reset; formal groups keep
capture=True so the same run report contains their counts.
"""

from __future__ import annotations

from typing import Any

from ut_project.coverage import (
    sample_accept,
    sample_cache,
    sample_pm_exc,
    sample_reset,
    sample_tlb,
    sample_trigger,
    sample_wb,
)
from ut_project.env import (
    AMO_OPCODE_CAS,
    AMO_OPCODE_LR,
    AMO_OPCODE_SC,
    EXCEPTION_INDICES,
    SIZE_B,
    SIZE_D,
    SIZE_H,
    SIZE_Q,
    SIZE_W,
    _DCACHE_REQ_FIELDS,
    _DTLB_REQ_FIELDS,
    _EXCINFO_FIELDS,
    _TO_INT_FIELDS,
    _TO_ROB_FIELDS,
    decode_uop_fields,
    expected_writeback_counts,
    extract_fields,
    logic_int,
)
from ut_project.tests.trigger_model import trigger_can_fire, trigger_cmp

SIZE_LABEL = {SIZE_B: "b", SIZE_H: "h", SIZE_W: "w", SIZE_D: "d", SIZE_Q: "q"}
DTLB_CMD_LABEL = {4: "atom_read", 5: "atom_write"}
DCACHE_CMD_LABEL = {
    6: "xlr", 7: "xsc", 8: "xa_swap", 9: "xa_add", 10: "xa_and",
    11: "xa_xor", 12: "xa_or", 13: "xa_min", 14: "xa_max",
    4: "xa_minu", 15: "xa_maxu",
    29: "xa_cas_b", 28: "xa_cas_h", 26: "xa_cas_w",
    27: "xa_cas_d", 24: "xa_cas_q",
}
MASK64 = (1 << 64) - 1


def _op_info(fu_op_type: int) -> dict[str, Any]:
    info = decode_uop_fields(fu_op_type)
    amo = info["amo_opcode"]
    if amo == AMO_OPCODE_LR:
        family = "lr"
    elif amo == AMO_OPCODE_SC:
        family = "sc"
    elif amo == AMO_OPCODE_CAS:
        family = "amocas_q" if info["is_amocas_q"] else "amocas_narrow"
    else:
        family = "amo"
    info["family"] = family
    info["op_class"] = (
        "lr" if family == "lr" else
        "sc" if family == "sc" else
        "amocas" if family.startswith("amocas") else "amo"
    )
    info["size_label"] = SIZE_LABEL.get(info["size"])
    return info


def _bits_from_event(event: dict[str, int]) -> dict[int, int]:
    return {b: int(event.get(f"exceptionVec_{b}", 0)) for b in EXCEPTION_INDICES}


def _exc_category(exc: dict[str, int]) -> str:
    names = [n for n in ("pf_ld", "pf_st", "af_ld", "af_st", "gpf_ld", "gpf_st")
             if exc.get(n, 0) == 1]
    if not names:
        return "none"
    if len(names) == 1:
        return names[0]
    return "multiple"


def _trigger_hit_branch(cfgs, enables, fullva, op_info, debug_mode):
    is_lr = op_info["is_lr"]
    is_sc = op_info["is_sc"]
    hits, store_hits, load_hits = [], [], []
    for j, cfg in enumerate(cfgs):
        cmp_ok = trigger_cmp(fullva, cfg["tdata2"], cfg["match_type"])
        common = (
            not cfg["select"] and not debug_mode and cmp_ok and bool(enables[j])
        )
        sh = bool(common and (not is_lr) and bool(cfg["store"]))
        lh = bool(common and (not is_sc) and bool(cfg["load"]))
        store_hits.append(sh)
        load_hits.append(lh)
        hits.append(sh or lh)
    return hits, store_hits, load_hits


def _trigger_eval(hit_cfgs, action_cfgs, enables, fullva, op_info,
                  debug_mode, can_raise):
    hits, store_hits, load_hits = _trigger_hit_branch(
        hit_cfgs, enables, fullva, op_info, debug_mode,
    )
    can = trigger_can_fire(hit_cfgs, hits)
    n = len(hit_cfgs)
    if any(can[j] and action_cfgs[j]["action"] == 1 for j in range(n)):
        action = 1
    elif (any(can[j] and action_cfgs[j]["action"] == 0 for j in range(n))
          and can_raise):
        action = 0xA
    else:
        action = 0xF
    breakpoint = int(action in (0, 0xA, 1))
    return {
        "hits": hits,
        "can_fire": can,
        "store_hits": store_hits,
        "load_hits": load_hits,
        "trigger": action,
        "breakpoint": breakpoint,
    }


class CoverageTracker:
    """Observe real DUT snapshots and sample formal functional coverage."""

    def __init__(self) -> None:
        self.cycle = 0
        self.active: dict[str, Any] | None = None
        self.pending_busy_offer = False
        self.prev_inputs: dict[str, int] | None = None
        self.prev_enable: list[int] | None = None
        self.prev_enable_change = False
        self.prev_update_valid = False
        self.t_enable_vec = [0, 0, 0, 0]
        self.trigger_cfgs = [
            {
                "tdata2": 0, "match_type": 0, "select": 0, "action": 0,
                "chain": 0, "store": 0, "load": 0,
            }
            for _ in range(4)
        ]
        self.trigger_written = [False] * 4
        self.last_write_group: int | None = None
        self.writes_since_tx: list[int] = []
        self.pre_exception_seen = False
        self.pre_trigger_cfg = False
        self.reset_prev = False
        self.reset_ctx: dict[str, Any] | None = None
        self.post_reset_first_pending = False
        self.idle_probe_pending = False
        self.fb_r1 = 0
        self.fb_r2 = 0
        self.fb_pending_clear = False
        self.fb_reset_seen = False
        self.fb_valid_history: list[int] = []
        self.pending_redirect_clear: list[str] | None = None

    # ------------------------------------------------------------------
    # Public hook used by AtomicsUnitEnv on every real cycle.
    # ------------------------------------------------------------------
    def observe(self, inputs: dict[str, int], snapshot: Any) -> None:
        self.cycle += 1
        inp = dict(inputs)
        o = {
            "in_ready": logic_int(snapshot["in_ready"], "in_ready"),
            "feedback_slow_valid": logic_int(
                snapshot["feedback_slow_valid"], "feedback_slow_valid"),
            "sbuf_flush_valid": logic_int(
                snapshot["sbuf_flush_valid"], "sbuf_flush_valid"),
            "toRob_valid": logic_int(snapshot["toRob_valid"], "toRob_valid"),
            "toIntRf_valid": logic_int(
                snapshot["toIntRf_valid"], "toIntRf_valid"),
            "excinfo_valid": logic_int(
                snapshot["excinfo_valid"], "excinfo_valid"),
        }
        o["dtlb"] = extract_fields(snapshot, _DTLB_REQ_FIELDS)
        o["dcache"] = extract_fields(snapshot, _DCACHE_REQ_FIELDS)
        o["rob"] = extract_fields(snapshot, _TO_ROB_FIELDS)
        o["to_int"] = extract_fields(snapshot, _TO_INT_FIELDS)
        o["excinfo"] = extract_fields(snapshot, _EXCINFO_FIELDS)

        reset_now = int(inp.get("reset", 0)) == 1
        reset_rising = reset_now and not self.reset_prev

        # Output-level exception info/redirect observations use the pre-edge
        # snapshot even on a reset assertion cycle.
        self._observe_redirect(inp, o, reset_now)
        self._observe_feedback(inp, o, reset_now)

        if reset_now:
            if self.reset_ctx is not None and self.cycle > self.reset_ctx["created_cycle"]:
                self._sample_reset_window(o)
            if reset_rising:
                self._begin_reset(o)
            self._clear_for_reset()
        else:
            if self.reset_ctx is not None:
                self._sample_reset_window(o)
            if (o["in_ready"] == 1 and o["toRob_valid"] == 0
                    and o["toIntRf_valid"] == 0 and self.idle_probe_pending):
                sample_wb(
                    rob_wb_idle="idle_after_last_rob_no_extra",
                    int_wb_extra_idle="idle_silent",
                )
                if self.post_reset_first_pending:
                    sample_reset(
                        reset_first_txn="first_txn_accepted_completed_once",
                    )
                    self.post_reset_first_pending = False
                self.idle_probe_pending = False
            if self.active is not None:
                self._observe_active_outputs(inp, o)
            self._observe_active_inputs(inp, o)
            if self.active is not None:
                exp_rob, exp_int = expected_writeback_counts(
                    self.active["fu_op_type"])
                if (len(self.active["to_rob"]) >= exp_rob
                        and len(self.active["to_int"]) >= exp_int):
                    tx = self.active
                    self._finalize_tx(tx)
                    self.active = None
                    self.idle_probe_pending = True

        curr_enables = [int(inp.get(f"trigger_enable_{i}", 0)) for i in range(4)]
        self.prev_enable_change = bool(
            self.prev_enable is not None and curr_enables != self.prev_enable)
        self.prev_update_valid = int(inp.get("trigger_update_valid", 0)) == 1
        self.prev_inputs = inp
        self.prev_enable = curr_enables
        self.t_enable_vec = [0, 0, 0, 0] if reset_now else list(curr_enables)
        self.reset_prev = reset_now

    # ------------------------------------------------------------------
    # Reset observations
    # ------------------------------------------------------------------
    def _begin_reset(self, o: dict[str, Any]) -> None:
        kinds: list[str] = []
        if self.pre_exception_seen or o["excinfo_valid"] == 1:
            kinds.append("after_exception")
        if self.pre_trigger_cfg:
            kinds.append("after_trigger_cfg")
        if not kinds and self.active is None:
            kinds.append("idle")
        for kind in kinds:
            sample_reset(reset_kind=kind)
        self.reset_ctx = {
            "kinds": kinds,
            "created_cycle": self.cycle,
            "pre_cfgs": [dict(c) for c in self.trigger_cfgs],
            "pre_written": list(self.trigger_written),
            "sampled_cleared": set(),
        }
        if "idle" in kinds:
            self.post_reset_first_pending = True

    def _sample_reset_window(self, o: dict[str, Any]) -> None:
        ctx = self.reset_ctx
        if ctx is None:
            return
        clean: list[str] = []
        if o["in_ready"] == 1:
            clean.append("in_ready_1")
        if o["dtlb"]["valid"] == 0 and o["dcache"]["valid"] == 0:
            clean.append("req_valid_0")
        if o["toRob_valid"] == 0:
            clean.append("to_rob_valid_0")
        if o["toIntRf_valid"] == 0:
            clean.append("to_intrf_valid_0")
        if o["excinfo_valid"] == 0:
            clean.append("exinfo_valid_0")
        if o["feedback_slow_valid"] == 0:
            clean.append("feedback_valid_0")
        for kind in ctx["kinds"]:
            for sig in clean:
                sample_reset(reset_kind=kind, reset_clean_signal=sig)
        if ("after_exception" in ctx["kinds"] and o["excinfo_valid"] == 0
                and "exception_info_cleared" not in ctx["sampled_cleared"]):
            sample_reset(
                reset_kind="after_exception",
                reset_cleared_state="exception_info_cleared",
            )
            ctx["sampled_cleared"].add("exception_info_cleared")

    def _clear_for_reset(self) -> None:
        self.active = None
        self.pending_busy_offer = False
        self.idle_probe_pending = False
        self.pending_redirect_clear = None
        self.pre_exception_seen = False
        self.pre_trigger_cfg = False
        self.writes_since_tx = []
        self.last_write_group = None
        self.fb_r1 = 0
        self.fb_r2 = 0
        self.fb_reset_seen = True

    # ------------------------------------------------------------------
    # Redirect / exceptionInfo observations
    # ------------------------------------------------------------------
    def _exception_kinds_from_bits(self, bits: dict[int, int]) -> list[str]:
        kinds = []
        if bits.get(4, 0) or bits.get(6, 0):
            kinds.append("misaligned")
        if bits.get(13, 0) or bits.get(15, 0):
            kinds.append("page_fault")
        if bits.get(5, 0) or bits.get(7, 0):
            kinds.append("access_fault")
        if bits.get(21, 0) or bits.get(23, 0):
            kinds.append("guest_page_fault")
        if bits.get(3, 0):
            kinds.append("breakpoint")
        return kinds

    def _observe_redirect(self, inp: dict[str, int], o: dict[str, Any],
                          reset_now: bool) -> None:
        if self.pending_redirect_clear is not None:
            kinds = self.pending_redirect_clear
            if o["excinfo_valid"] == 0:
                for kind in kinds:
                    sample_pm_exc(
                        redirect_exception_kind=kind,
                        redirect_event="exinfo_cleared_after_redirect",
                    )
                self.pending_redirect_clear = None
            elif reset_now:
                self.pending_redirect_clear = None
        redirect = int(inp.get("redirect_valid", 0)) == 1
        if o["excinfo_valid"] == 1:
            self.pre_exception_seen = True
            bits = _bits_from_event(o["excinfo"])
            kinds = self._exception_kinds_from_bits(bits)
            value = o["excinfo"]["is_vs_nonleaf"]
            sample_tlb(tlb_exinfo_vs_nonleaf_pte=(
                "vs_nonleaf_one" if value == 1 else "vs_nonleaf_zero"))
            if redirect:
                self.pending_redirect_clear = kinds
            else:
                for kind in kinds:
                    sample_pm_exc(
                        redirect_exception_kind=kind,
                        redirect_event="exinfo_held_no_redirect",
                    )
        elif redirect and not reset_now:
            sample_pm_exc(redirect_event="redirect_without_exinfo")

    # ------------------------------------------------------------------
    # feedbackSlow observations (two-stage pipeline model)
    # ------------------------------------------------------------------
    def _observe_feedback(self, inp: dict[str, int], o: dict[str, Any],
                          reset_now: bool) -> None:
        valid = int(inp.get("in_valid", 0))
        ready = o["in_ready"]
        actual = o["feedback_slow_valid"]
        expected = self.fb_r2
        prev_valid = (self.prev_inputs or {}).get("in_valid", 0) \
            if self.prev_inputs is not None else 0
        if valid == 1:
            if ready == 1:
                sample_wb(feedback_ready="valid_while_ready1")
                sample_wb(feedback_pattern="ready1_pulse")
            else:
                sample_wb(feedback_ready="valid_while_ready0")
                sample_wb(feedback_pattern="during_busy_ready0")
            run_len = 1
            for v in reversed(self.fb_valid_history):
                if v == 1:
                    run_len += 1
                else:
                    break
            if prev_valid == 0:
                sample_wb(feedback_pattern="idle_then_pulse")
            if run_len == 1:
                sample_wb(feedback_pattern="single_pulse")
            elif run_len >= 2:
                sample_wb(feedback_pattern="continuous_multi_cycle")
        if actual == expected == 1:
            sample_wb(feedback_latency="two_cycle_delay_match")
        if self.fb_pending_clear and actual == 0 and expected == 0:
            sample_wb(feedback_latency="reset_clears_pipeline")
            self.fb_pending_clear = False
        if (actual == 1 and not reset_now
                and len(self.fb_valid_history) >= 2
                and self.fb_valid_history[-2] == 1
                and self.fb_reset_seen):
            sample_wb(feedback_latency="post_reset_rebuild")
            self.fb_reset_seen = False
        pending = (self.fb_r1 or self.fb_r2)
        if reset_now:
            if pending:
                self.fb_pending_clear = True
            self.fb_r1 = 0
            self.fb_r2 = 0
            self.fb_reset_seen = True
        else:
            self.fb_r2 = self.fb_r1
            self.fb_r1 = valid
        self.fb_valid_history.append(valid)

    # ------------------------------------------------------------------
    # Active transaction output-side observations
    # ------------------------------------------------------------------
    def _observe_active_outputs(self, inp: dict[str, int],
                                o: dict[str, Any]) -> None:
        tx = self.active
        dreq = o["dtlb"]
        dc = o["dcache"]

        # TLB request outputs.
        if dreq["valid"] == 1:
            req = dict(dreq)
            req["cycle"] = self.cycle
            tx["dtlb_req_cycles"].append(self.cycle)
            tx["dtlb_req_fields"].append(req)

        # Phase inference from observed state-visible outputs.
        if dreq["valid"] == 1:
            tx["phase"] = "tlb"
        elif tx.get("phase") == "tlb" and dreq["valid"] == 0:
            tx["phase"] = "pm"
        elif tx.get("phase") == "pm":
            if o["sbuf_flush_valid"] == 1:
                tx["phase"] = "wait"
            elif o["toRob_valid"] == 1:
                tx["phase"] = "finish"
            else:
                tx["phase"] = "cache_req"
        elif tx.get("phase") == "wait":
            if o["sbuf_flush_valid"] == 0:
                tx["phase"] = "cache_req"
        if tx.get("phase") == "wait":
            tx["saw_wait_phase"] = True

        # sbuffer flush site mask from the observed state phase.
        if o["sbuf_flush_valid"] == 1:
            tx["saw_flush_valid"] = True
            if tx.get("phase") == "tlb":
                tx["flush_mask"] |= 1
            elif tx.get("phase") == "pm":
                tx["flush_mask"] |= 2
            elif tx.get("phase") == "wait":
                tx["flush_mask"] |= 4

        # Data cache request channel.
        if dc["valid"] == 1:
            if "first_req_valid_cycle" not in tx:
                tx["first_req_valid_cycle"] = self.cycle
            req = dict(dc)
            req["cycle"] = self.cycle
            tx["dcache_reqs_obs"].append(req)
            ready = int(inp.get("dcache_req_ready", 0))
            if ready == 0:
                tx["req_wait_current"] += 1
                if tx["req_wait_current"] > tx.get("max_req_wait", 0):
                    tx["max_req_wait"] = tx["req_wait_current"]
            else:
                tx["dcache_hs"].append(dict(req))
                if "first_hs_cycle" not in tx:
                    tx["first_hs_cycle"] = self.cycle
                self._sample_cache_req_handshake(tx, req)
                tx["req_wait_current"] = 0
                tx["phase"] = "resp"

        family = tx["op_info"]["family"]
        block_lr = int(inp.get("dcache_block_lr", 0))
        if family == "lr":
            if block_lr == 1 and dc["valid"] == 0:
                tx["saw_block_lr_high"] = True
                if not tx.get("lr_blocked_sampled"):
                    sample_cache(cache_req_gate="lr_blocked")
                    tx["lr_blocked_sampled"] = True
            if (tx.get("saw_block_lr_high") and block_lr == 0
                    and dc["valid"] == 1):
                tx["lr_released"] = True
        else:
            if (tx.get("phase") == "cache_req" and dc["valid"] == 0
                    and len(tx["stds"]) < tx["required_stds"]
                    and not tx.get("early_std_wait_sampled")):
                sample_cache(cache_req_gate="nonlr_wait_std")
                tx["early_std_wait_sampled"] = True
            if family == "sc" and block_lr == 1:
                if tx.get("phase") == "cache_req" or dc["valid"] == 1:
                    tx["sc_block_lr_ignored_seen"] = True

        # Writeback outputs.
        if o["toRob_valid"] == 1:
            ev = dict(o["rob"])
            ev["cycle"] = self.cycle
            tx["to_rob"].append(ev)
        exp_rob, exp_int = expected_writeback_counts(tx["fu_op_type"])
        if (len(tx["to_int"]) >= exp_int and exp_rob > exp_int
                and o["toIntRf_valid"] == 0 and o["toRob_valid"] == 1):
            tx["extra_wb_silent"] = True
        if o["toIntRf_valid"] == 1:
            ev = dict(o["to_int"])
            ev["cycle"] = self.cycle
            tx["to_int"].append(ev)
        if o["excinfo_valid"] == 1:
            ev = dict(o["excinfo"])
            ev["cycle"] = self.cycle
            tx["excinfo_events"].append(ev)

    def _sample_cache_req_handshake(self, tx: dict[str, Any],
                                    req: dict[str, int]) -> None:
        cmd_label = DCACHE_CMD_LABEL.get(req["cmd"])
        op_info = tx["op_info"]
        family = op_info["family"]
        size_label = op_info["size_label"]
        wait = tx.get("max_req_wait", 0)
        bp = "none" if wait == 0 else (
            "one_cycle" if wait == 1 else "multi_cycle")
        kwargs: dict[str, Any] = {
            "cache_req_mask": req["amo_mask"],
            "cache_req_word_idx": req["word_idx"],
            "cache_req_backpressure": bp,
        }
        if cmd_label is not None:
            kwargs["cache_req_cmd"] = cmd_label
        if family in ("lr", "sc", "amo", "amocas_narrow", "amocas_q"):
            kwargs["cache_req_op_family"] = family
        if size_label is not None:
            kwargs["cache_req_size"] = size_label
        tx["max_req_wait"] = 0
        sample_cache(**kwargs)

    # ------------------------------------------------------------------
    # Active transaction input-side observations
    # ------------------------------------------------------------------
    def _new_tx(self, inp: dict[str, int]) -> dict[str, Any]:
        fu = int(inp["in_fuOpType"])
        info = _op_info(fu)
        if info["family"] == "amocas_q":
            required = 4
        elif info["family"] == "amocas_narrow":
            required = 2
        else:
            required = 1
        return {
            "fu_op_type": fu,
            "op_info": info,
            "sta_accepts": [{
                "cycle": self.cycle,
                "fu_op_type": fu,
                "src0": int(inp["in_src0"]),
                "rob_idx_flag": int(inp["in_robIdx_flag"]),
                "rob_idx_value": int(inp["in_robIdx_value"]),
                "rob_idx_is_former": int(inp["in_robIdx_isFormer"]),
                "pdest": int(inp["in_pdest"]),
            }],
            "accept_cycles": [self.cycle],
            "pdest1": int(inp["in_pdest"]),
            "pdest2": None,
            "required_stds": required,
            "stds": [],
            "dtlb_req_cycles": [],
            "dtlb_req_fields": [],
            "saw_first_ignored": False,
            "saw_miss": False,
            "final_dtlb_resp": None,
            "final_dtlb_resp_cycle": None,
            "pm_due_cycle": None,
            "pm_info": None,
            "dcache_reqs_obs": [],
            "dcache_hs": [],
            "req_wait_current": 0,
            "max_req_wait": 0,
            "dcache_resps": [],
            "saw_replay_miss": False,
            "saw_wait_miss": False,
            "final_dcache_resp": None,
            "final_dcache_resp_cycle": None,
            "latch_enable_due_cycle": None,
            "cache_error_enable_actual": None,
            "to_rob": [],
            "to_int": [],
            "excinfo_events": [],
            "flush_mask": 0,
            "saw_flush_valid": False,
            "saw_wait_phase": False,
            "extra_wb_silent": False,
            "phase": "tlb",
            "trig_eval": None,
            "trig_update_here": False,
            "trig_update_prev": False,
            "trig_enable_change_here": False,
            "trig_enable_change_prev": False,
        }

    def _current_enables(self, inp: dict[str, int]) -> list[int]:
        return [int(inp.get(f"trigger_enable_{i}", 0)) for i in range(4)]

    def _apply_tupdate(self, inp: dict[str, int], cfgs: list[dict[str, int]]):
        if int(inp.get("trigger_update_valid", 0)) != 1:
            return
        addr = int(inp.get("trigger_update_addr", 0))
        cfgs[addr] = {
            "tdata2": int(inp.get("trigger_update_tdata2", 0)),
            "match_type": int(inp.get("trigger_update_matchType", 0)),
            "select": int(inp.get("trigger_update_select", 0)),
            "action": int(inp.get("trigger_update_action", 0)),
            "chain": int(inp.get("trigger_update_chain", 0)),
            "store": int(inp.get("trigger_update_store", 0)),
            "load": int(inp.get("trigger_update_load", 0)),
        }

    def _record_tupdate(self, inp: dict[str, int]) -> None:
        if int(inp.get("trigger_update_valid", 0)) != 1:
            return
        addr = int(inp.get("trigger_update_addr", 0))
        sample_trigger(trigger_cfg_group=addr)
        self._apply_tupdate(inp, self.trigger_cfgs)
        self.trigger_written[addr] = True
        self.last_write_group = addr
        self.writes_since_tx.append(addr)
        self.pre_trigger_cfg = True

    def _observe_active_inputs(self, inp: dict[str, int],
                               o: dict[str, Any]) -> None:
        tx = self.active
        # s_pm cycle observations (cycle after accepted non-miss dtlb response).
        if tx is not None and tx.get("pm_due_cycle") == self.cycle:
            fr = tx["final_dtlb_resp"]
            pbmt_val = fr["pbmt"]
            pmp_mmio = int(inp.get("pmp_mmio", 0))
            pmp_ld = int(inp.get("pmp_ld", 0))
            pmp_st = int(inp.get("pmp_st", 0))
            tx["pm_info"] = {
                "pbmt": pbmt_val,
                "pmp_mmio": pmp_mmio,
                "pmp_ld": pmp_ld,
                "pmp_st": pmp_st,
            }
            sample_pm_exc(
                pm_pbmt=pbmt_val,
                pm_pmp_mmio=pmp_mmio,
                pm_pmp_ld=pmp_ld,
                pm_pmp_st=pmp_st,
            )
            can_raise = int(inp.get("trigger_can_raise_bp_exp", 0))
            if tx.get("trig_eval") is not None:
                tx["trig_eval"]["can_raise"] = can_raise
            tx["pm_due_cycle"] = None

        # cacheErrorEnable at the s_cache_resp_latch cycle.
        if (tx is not None
                and tx.get("latch_enable_due_cycle") == self.cycle):
            tx["cache_error_enable_actual"] = int(
                inp.get("csr_cache_error_enable", 0))
            tx["latch_enable_due_cycle"] = None

        # sta acceptance / busy rejection.
        in_valid = int(inp.get("in_valid", 0)) == 1
        in_ready = o["in_ready"] == 1
        if tx is not None:
            if in_valid and not in_ready:
                if not tx.get("busy_reject_sampled"):
                    sample_accept(accept_event="busy_reject")
                    tx["busy_reject_sampled"] = True
                self.pending_busy_offer = True
            elif in_valid and in_ready:
                info = _op_info(int(inp["in_fuOpType"]))
                if (tx["op_info"]["family"] == "amocas_q"
                        and len(tx["sta_accepts"]) == 1
                        and info["is_amocas_q"]
                        and info["uop_idx"] == 2):
                    tx["sta_accepts"].append({
                        "cycle": self.cycle,
                        "fu_op_type": int(inp["in_fuOpType"]),
                        "src0": int(inp["in_src0"]),
                        "rob_idx_flag": int(inp["in_robIdx_flag"]),
                        "rob_idx_value": int(inp["in_robIdx_value"]),
                        "rob_idx_is_former": int(inp["in_robIdx_isFormer"]),
                        "pdest": int(inp["in_pdest"]),
                    })
                    tx["accept_cycles"].append(self.cycle)
                    tx["pdest2"] = int(inp["in_pdest"])
                    sample_accept(accept_event="q_second_accept")
        else:
            if in_valid and in_ready:
                tx = self._new_tx(inp)
                self.active = tx
                info = tx["op_info"]
                sample_accept(
                    accept_event="idle_accept",
                    accept_op=info["family"],
                    accept_size=info["size_label"],
                )
                if self.pending_busy_offer:
                    sample_accept(accept_event="busy_then_next")
                    self.pending_busy_offer = False
        tx = self.active
        if (tx is not None and tx["op_info"]["family"] == "amocas_q"
                and len(tx["sta_accepts"]) == 2 and not in_ready):
            if not tx.get("q_ready_closed_sampled"):
                sample_accept(accept_event="q_ready_closed")
                tx["q_ready_closed_sampled"] = True

        if tx is None:
            self._record_tupdate(inp)
            return

        # std operand pulses.
        for lane in (0, 1):
            if int(inp.get(f"store{lane}_valid", 0)) == 1:
                fu = int(inp.get(f"store{lane}_fuOpType", 0))
                tx["stds"].append({
                    "cycle": self.cycle,
                    "lane": lane,
                    "uop_idx": (fu >> 7) & 0x3,
                    "src0": int(inp.get(f"store{lane}_src0", 0)),
                })

        # dtlb response inputs.
        if int(inp.get("dtlb_resp_valid", 0)) == 1:
            miss = int(inp.get("dtlb_resp_miss", 0))
            req_cycles = tx["dtlb_req_cycles"]
            if (req_cycles and req_cycles[-1] == self.cycle
                    and len(req_cycles) == 1
                    and not tx["saw_first_ignored"]):
                tx["saw_first_ignored"] = True
            elif miss == 1:
                tx["saw_miss"] = True
            elif req_cycles and not (
                    len(req_cycles) == 1 and req_cycles[0] == self.cycle):
                exc = {
                    "pf_ld": int(inp.get("dtlb_resp_pf_ld", 0)),
                    "pf_st": int(inp.get("dtlb_resp_pf_st", 0)),
                    "af_ld": int(inp.get("dtlb_resp_af_ld", 0)),
                    "af_st": int(inp.get("dtlb_resp_af_st", 0)),
                    "gpf_ld": int(inp.get("dtlb_resp_gpf_ld", 0)),
                    "gpf_st": int(inp.get("dtlb_resp_gpf_st", 0)),
                }
                tx["final_dtlb_resp"] = {
                    "paddr": int(inp.get("dtlb_resp_paddr", 0)),
                    "gpaddr": int(inp.get("dtlb_resp_gpaddr", 0)),
                    "fullva": int(inp.get("dtlb_resp_fullva", 0)),
                    "pbmt": int(inp.get("dtlb_resp_pbmt", 0)),
                    "is_vs_nonleaf": int(
                        inp.get("dtlb_resp_is_vs_nonleaf", 0)),
                    "exc": exc,
                    "cycle": self.cycle,
                }
                tx["final_dtlb_resp_cycle"] = self.cycle
                tx["pm_due_cycle"] = self.cycle + 1
                exc_cat = _exc_category(exc)
                op_side = "lr" if tx["op_info"]["is_lr"] else "nonlr"
                sample_tlb(tlb_excp_field=exc_cat, tlb_excp_op=op_side)
                hit_cfgs = [dict(c) for c in self.trigger_cfgs]
                action_cfgs = [dict(c) for c in self.trigger_cfgs]
                self._apply_tupdate(inp, action_cfgs)
                enables = list(self.t_enable_vec)
                curr_enables = self._current_enables(inp)
                tx["trig_eval"] = {
                    "hit_cfgs": hit_cfgs,
                    "action_cfgs": action_cfgs,
                    "enables": enables,
                    "fullva": int(inp.get("dtlb_resp_fullva", 0)),
                    "op_info": dict(tx["op_info"]),
                    "debug_mode": int(inp.get("trigger_debug_mode", 0)),
                    "can_raise": int(
                        inp.get("trigger_can_raise_bp_exp", 0)),
                    "update_here": int(
                        inp.get("trigger_update_valid", 0)) == 1,
                    "update_prev": self.prev_update_valid,
                    "enable_change_here": (
                        self.prev_enable is not None
                        and curr_enables != self.prev_enable),
                    "enable_change_prev": self.prev_enable_change,
                }
                tx["trig_update_here"] = int(
                    inp.get("trigger_update_valid", 0)) == 1
                tx["trig_update_prev"] = self.prev_update_valid
                tx["trig_enable_change_here"] = (
                    self.prev_enable is not None
                    and curr_enables != self.prev_enable)
                tx["trig_enable_change_prev"] = self.prev_enable_change

        # dcache response inputs.
        if int(inp.get("dcache_resp_valid", 0)) == 1:
            resp = {
                "cycle": self.cycle,
                "data": int(inp.get("dcache_resp_data", 0)),
                "id": int(inp.get("dcache_resp_id", 0)),
                "miss": int(inp.get("dcache_resp_miss", 0)),
                "replay": int(inp.get("dcache_resp_replay", 0)),
                "error": int(inp.get("dcache_resp_error", 0)),
                "tl_denied": int(inp.get("dcache_resp_tl_denied", 0)),
                "tl_corrupt": int(inp.get("dcache_resp_tl_corrupt", 0)),
            }
            tx["dcache_resps"].append(resp)
            if resp["miss"] and resp["replay"]:
                tx["saw_replay_miss"] = True
            elif resp["miss"] and not resp["replay"]:
                tx["saw_wait_miss"] = True
            else:
                tx["final_dcache_resp"] = resp
                tx["final_dcache_resp_cycle"] = self.cycle
                tx["latch_enable_due_cycle"] = self.cycle + 1

        # Trigger configuration writes are effective from next cycle.
        self._record_tupdate(inp)

    # ------------------------------------------------------------------
    # Transaction finalization coverage
    # ------------------------------------------------------------------
    def _finalize_tx(self, tx: dict[str, Any]) -> None:
        self._sample_accept_final(tx)
        self._sample_tlb_final(tx)
        self._sample_pm_final(tx)
        self._sample_trigger_final(tx)
        self._sample_cache_final(tx)
        self._sample_wb_final(tx)
        self._sample_reset_after_tx(tx)

    def _sample_accept_final(self, tx: dict[str, Any]) -> None:
        info = tx["op_info"]
        acc = tx["sta_accepts"]
        to_int = tx["to_int"]
        if info["family"] == "amocas_q" and len(acc) == 2:
            if (len(to_int) >= 2
                    and to_int[0]["pdest"] == acc[0]["pdest"]
                    and to_int[1]["pdest"] == acc[1]["pdest"]):
                sample_accept(accept_latch_scope="dual_pdest")
        elif info["family"] != "amocas_q" and to_int:
            if to_int[0]["pdest"] == acc[0]["pdest"]:
                sample_accept(accept_latch_scope="single_pdest")

        stds = tx["stds"]
        count = len(stds)
        same_cycle_dual = any(
            stds[i]["cycle"] == stds[j]["cycle"]
            for i in range(count) for j in range(i + 1, count)
        )
        collections: list[str] = []
        first_req = tx.get("first_req_valid_cycle")
        if info["family"] in ("lr", "sc", "amo") and count == 1:
            if info["family"] != "lr":
                collections.append("single_slot0")
        if info["family"] == "lr":
            std_cycles = [s["cycle"] for s in stds]
            if first_req is not None and (not std_cycles
                                          or first_req < min(std_cycles)):
                collections.append("lr_data_absent_at_req")
        elif info["family"] == "amocas_narrow" and count == 2:
            collections.append("cas_d_dual_same_cycle" if same_cycle_dual
                               else "cas_d_split_cycles")
        elif info["family"] == "amocas_q" and count == 4:
            collections.append("cas_q_partial_same_cycle" if same_cycle_dual
                               else "cas_q_four_slots")
        if count in (1, 2, 4):
            sample_accept(std_slot_count={
                1: "slot_count_1", 2: "slot_count_2", 4: "slot_count_4"
            }[count])
        has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
        size_label = info["size_label"]
        if has_req and size_label is not None:
            if collections:
                for cat in collections:
                    sample_accept(std_collection=cat,
                                  std_broadcast_size=size_label)
            else:
                sample_accept(std_broadcast_size=size_label)
        elif collections:
            for cat in collections:
                sample_accept(std_collection=cat)

        if info["family"] == "lr":
            std_cycles = [s["cycle"] for s in stds]
            if first_req is not None and (not std_cycles
                                          or first_req < min(std_cycles)):
                sample_accept(std_gate_timing="lr_req_independent_of_std")
        if info["family"] in ("sc", "amo", "amocas_narrow", "amocas_q"):
            if tx.get("early_std_wait_sampled"):
                sample_accept(
                    std_gate_timing="nonlr_wait_before_data_valid")
            if (first_req is not None and stds
                    and len(stds) >= tx["required_stds"]):
                last_std = max(s["cycle"] for s in stds)
                if first_req >= last_std + 2:
                    sample_accept(
                        std_gate_timing="nonlr_req_after_data_valid_delay")

    def _sample_tlb_final(self, tx: dict[str, Any]) -> None:
        info = tx["op_info"]
        req_cycles = tx["dtlb_req_cycles"]
        first_req = tx["dtlb_req_fields"][0] if tx["dtlb_req_fields"] else None
        if first_req is not None:
            cmd_label = DTLB_CMD_LABEL.get(first_req["cmd"])
            if tx["saw_first_ignored"] and tx["saw_miss"]:
                cat = "first_resp_and_miss"
            elif tx["saw_first_ignored"]:
                cat = "first_resp_ignored"
            elif tx["saw_miss"]:
                cat = "miss_polled"
            else:
                cat = "clean_nonmiss"
            if cmd_label is not None:
                sample_tlb(dtlb_req_cmd=cmd_label,
                           dtlb_req_response_filter=cat)
            else:
                sample_tlb(dtlb_req_response_filter=cat)
            accept_cycle = tx["accept_cycles"][0]
            final_resp_cycle = tx["final_dtlb_resp_cycle"]
            if final_resp_cycle is None:
                final_resp_cycle = max(req_cycles)
            bit0 = bool(req_cycles and req_cycles[0] == accept_cycle + 1)
            bit1 = bool(req_cycles) and all(
                c in req_cycles for c in range(req_cycles[0],
                                               final_resp_cycle + 1))
            bit2 = bool(req_cycles) and max(req_cycles) == final_resp_cycle
            mask = (1 if bit0 else 0) | (2 if bit1 else 0) | (4 if bit2 else 0)
            if mask == 7:
                sample_tlb(dtlb_req_timing_contract=7)

        rob = tx["to_rob"][0] if tx["to_rob"] else None
        size_label = info["size_label"]
        bits = _bits_from_event(rob) if rob is not None else {}
        if rob is not None and size_label is not None:
            if bits.get(4, 0):
                align_result = "misaligned_load"
            elif bits.get(6, 0):
                align_result = "misaligned_store"
            else:
                align_result = "aligned"
            sample_tlb(tlb_align_size=size_label,
                       tlb_align_result=align_result)

        fr = tx["final_dtlb_resp"]
        has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
        if fr is not None:
            exc = fr["exc"]
            any_exc = any(exc.values())
            rob_exc = any(bits.values())
            if not has_req and (any_exc or rob_exc):
                sample_tlb(tlb_excp_route="tlb_exc_skip_cache")
            elif not any_exc and not rob_exc and has_req:
                sample_tlb(tlb_excp_route="clean_cache_flow")
            if tx["dcache_hs"]:
                hs = tx["dcache_hs"][0]
                paddr = fr["paddr"] & ((1 << 48) - 1)
                fullva = fr["fullva"] & ((1 << 50) - 1)
                exp_addr = paddr & ~0x3F
                exp_vaddr = fullva & ~0x3F
                exp_idx = (paddr >> 3) & 0x7
                if (hs["addr"] == exp_addr and hs["vaddr"] == exp_vaddr
                        and hs["word_idx"] == exp_idx):
                    sample_tlb(
                        tlb_resp_derivation="normal_addr_derivation_match")
            if tx["excinfo_events"]:
                first = tx["excinfo_events"][0]
                acc = tx["sta_accepts"][0]
                if (first["robIdx_flag"] == acc["rob_idx_flag"]
                        and first["robIdx_value"] == acc["rob_idx_value"]
                        and first["robIdx_isFormer"] == acc["rob_idx_is_former"]
                        and first["vaddr"] == fr["fullva"]
                        and first["gpaddr"] == fr["gpaddr"]
                        and first["is_vs_nonleaf"] == fr["is_vs_nonleaf"]):
                    sample_tlb(
                        tlb_resp_derivation="exception_info_fields_match")

        mask = tx["flush_mask"] if tx["saw_flush_valid"] else 0
        if mask in (0, 1, 2, 3, 4, 7):
            sample_tlb(sbuf_flush_site_mask=mask)
        if rob is not None and not any(bits.values()) and has_req:
            path = "wait_then_req" if tx.get("saw_wait_phase") else "empty_direct"
            opcat = "lr" if info["is_lr"] else "amo"
            sample_tlb(sbuf_path=path, sbuf_op=opcat)

    def _sample_pm_final(self, tx: dict[str, Any]) -> None:
        info = tx["op_info"]
        op_side = "lr" if info["is_lr"] else "nonlr"
        rob = tx["to_rob"][0] if tx["to_rob"] else None
        if rob is None:
            return
        bits = _bits_from_event(rob)
        b5, b7 = bits.get(5, 0), bits.get(7, 0)
        if b5 and b7:
            pa_fault = "both"
        elif b5:
            pa_fault = "load_only"
        elif b7:
            pa_fault = "store_only"
        else:
            pa_fault = "none"
        sample_pm_exc(pm_pa_fault=pa_fault, pm_pa_op=op_side)
        is_mmio_label = "mmio" if rob.get("isMMIO") == 1 else "not_mmio"
        if tx.get("pm_info") is not None:
            sample_pm_exc(pm_pbmt=tx["pm_info"]["pbmt"],
                          pm_is_mmio=is_mmio_label)
        else:
            sample_pm_exc(pm_is_mmio=is_mmio_label)
        fr = tx["final_dtlb_resp"]
        tlb_exc = bool(fr and any(fr["exc"].values()))
        if any(bits.get(b, 0) for b in (13, 15, 21, 23)):
            tlb_exc = True
        align_exc = bool(bits.get(4, 0) or bits.get(6, 0))
        pm = tx.get("pm_info") or {}
        pa_exc = bool(pm.get("pmp_ld") or pm.get("pmp_st")
                      or pm.get("pmp_mmio")
                      or pm.get("pbmt") in (1, 2))
        trig_exc = bool(bits.get(3, 0))
        causes = []
        if tlb_exc:
            causes.append("tlb_va")
        if align_exc:
            causes.append("align")
        if pa_exc:
            causes.append("pa")
        if trig_exc:
            causes.append("trigger_bp")
        if not causes:
            cause_label = "none"
        elif len(causes) == 1:
            cause_label = causes[0]
        else:
            cause_label = "multiple"
        sample_pm_exc(pm_exc_cause=cause_label)
        has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
        if not causes and has_req:
            sample_pm_exc(pm_route="normal_cache_flow")
        for cause in causes:
            route = {
                "tlb_va": "skip_tlb_exception",
                "align": "skip_align_exception",
                "pa": "skip_pa_exception",
                "trigger_bp": "skip_breakpoint",
            }[cause]
            sample_pm_exc(pm_route=route)
        trig = rob.get("trigger")
        bp = bits.get(3, 0)
        if trig == 0xF and not bp:
            sample_pm_exc(pm_trigger_latch="no_hit_0xF")
        elif trig == 1 and bp:
            sample_pm_exc(pm_trigger_latch="action1_0x1")
        elif trig == 0xA and bp:
            sample_pm_exc(pm_trigger_latch="actionA_0xA")
        resp = tx["final_dcache_resp"]
        if resp is not None:
            e = resp["error"]
            d = resp["tl_denied"]
            c = resp["tl_corrupt"]
            if d and (e or c):
                resp_cat = "denied_plus_other"
            elif e and c:
                resp_cat = "corrupt_and_error"
            elif d:
                resp_cat = "denied_only"
            elif c:
                resp_cat = "corrupt_only"
            elif e:
                resp_cat = "error_only"
            else:
                resp_cat = "clean"
            enable = tx.get("cache_error_enable_actual")
            if enable is None:
                enable = 0
            if bits.get(19, 0):
                exc_cat = "hardware_error"
            elif bits.get(5, 0):
                exc_cat = "load_access_fault"
            elif bits.get(7, 0):
                exc_cat = "store_access_fault"
            else:
                exc_cat = "none"
            sample_pm_exc(
                cache_error_enable=int(enable),
                cache_error_resp=resp_cat,
                cache_error_op=op_side,
                cache_error_exc_bits=exc_cat,
            )

    def _sample_trigger_final(self, tx: dict[str, Any]) -> None:
        ev = tx.get("trig_eval")
        rob = tx["to_rob"][0] if tx["to_rob"] else None
        if ev is None or rob is None:
            self.writes_since_tx = []
            return
        result = _trigger_eval(
            ev["hit_cfgs"], ev["action_cfgs"], ev["enables"],
            ev["fullva"], ev["op_info"], ev["debug_mode"], ev["can_raise"],
        )
        bits = _bits_from_event(rob)
        actual_trigger = rob.get("trigger")
        actual_bp = bits.get(3, 0)
        if (result["trigger"] != actual_trigger
                or result["breakpoint"] != actual_bp):
            self.writes_since_tx = []
            return
        fullva = ev["fullva"]
        mask50 = (1 << 50) - 1
        a50 = fullva & mask50
        for j, cfg in enumerate(ev["hit_cfgs"]):
            if not ev["enables"][j]:
                continue
            mt = cfg["match_type"]
            if mt not in (0, 2, 3):
                continue
            b50 = cfg["tdata2"] & mask50
            boundary = ("equal" if a50 == b50 else
                        "greater" if a50 > b50 else "less")
            sample_trigger(trigger_cfg_match_type=mt,
                           trigger_cmp_boundary=boundary)
        store_any = any(result["store_hits"])
        load_any = any(result["load_hits"])
        if store_any and load_any:
            branch = "both_hit"
        elif store_any:
            branch = "store_hit_only"
        elif load_any:
            branch = "load_hit_only"
        else:
            branch = "no_hit"
        sample_trigger(
            trigger_op_class=ev["op_info"]["op_class"],
            trigger_hit_branch=branch,
        )
        is_lr = ev["op_info"]["is_lr"]
        is_sc = ev["op_info"]["is_sc"]
        for j, cfg in enumerate(ev["hit_cfgs"]):
            cmp_ok = trigger_cmp(fullva, cfg["tdata2"], cfg["match_type"])
            branch_ok = (
                ((not is_lr) and bool(cfg["store"]))
                or ((not is_sc) and bool(cfg["load"]))
            )
            if not (cmp_ok and branch_ok):
                continue
            if cfg["select"]:
                sample_trigger(trigger_mask_condition="select_blocks")
            elif ev["debug_mode"]:
                sample_trigger(trigger_mask_condition="debug_mode_blocks")
            elif not ev["enables"][j]:
                sample_trigger(trigger_mask_condition="tEnableVec_blocks")
            elif result["hits"][j]:
                sample_trigger(trigger_mask_condition="enabled_allows")
        any_hit = any(result["hits"])
        can = result["can_fire"]
        has_action1 = any(can[j] and ev["action_cfgs"][j]["action"] == 1
                          for j in range(4))
        has_action0 = any(can[j] and ev["action_cfgs"][j]["action"] == 0
                          for j in range(4))
        if actual_trigger == 1:
            sample_trigger(trigger_action_result="action1_0x1")
        elif actual_trigger == 0xA:
            sample_trigger(trigger_action_result="action0_bp_0xA")
        elif actual_trigger == 0xF and not actual_bp:
            if has_action0 and not ev["can_raise"]:
                sample_trigger(
                    trigger_action_result="action0_nobp_0xF")
            else:
                sample_trigger(trigger_action_result="no_hit_0xF")
        if has_action1 and has_action0:
            sample_trigger(
                trigger_action_priority="action1_overrides_action0")
        if has_action0 and ev["can_raise"]:
            sample_trigger(trigger_action_priority="action0_bp_exp_raises")
        if has_action0 and not ev["can_raise"]:
            sample_trigger(
                trigger_action_priority="action0_without_bp_exp_none")
        if sum(1 for h in result["hits"] if h) >= 2 or sum(can) >= 2:
            sample_trigger(
                trigger_action_priority="multiple_groups_concurrent")
        if any(can) and all(not cfg["chain"] for cfg in ev["hit_cfgs"]):
            sample_trigger(trigger_chain_result="chain_off_fires")
        hit_cfgs = ev["hit_cfgs"]
        for j in range(1, 4):
            prev_chain = bool(hit_cfgs[j - 1]["chain"])
            if (prev_chain and result["hits"][j - 1] and result["hits"][j]
                    and can[j]):
                sample_trigger(trigger_chain_result="chain_prev_hit_fires")
            if (prev_chain and not result["hits"][j - 1]
                    and result["hits"][j] and not can[j]):
                sample_trigger(trigger_chain_result="chain_prev_miss_blocks")
        has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
        if actual_bp:
            sample_trigger(trigger_bp_route="breakpoint_skip_cache")
        elif has_req:
            sample_trigger(trigger_bp_route="no_breakpoint_normal_cache")
        for j in range(4):
            act = ev["action_cfgs"][j]["action"]
            if can[j] and ((act == 1 and actual_trigger == 1)
                           or (act == 0 and actual_trigger == 0xA)):
                sample_trigger(trigger_match_group=j)
        if tx.get("trig_update_here"):
            sample_trigger(trigger_cfg_effect="write_cycle_old_value")
        if tx.get("trig_update_prev"):
            sample_trigger(trigger_cfg_effect="write_effective_next_cycle")
        if tx.get("trig_enable_change_here"):
            sample_trigger(trigger_cfg_effect="enable_delay_old_value")
        if tx.get("trig_enable_change_prev"):
            sample_trigger(
                trigger_cfg_effect="enable_next_cycle_new_value")
        if len(self.writes_since_tx) == 1:
            sample_trigger(
                trigger_cfg_effect="isolated_group_write_effect")
        if (self.last_write_group is not None
                and any(can[j] and j != self.last_write_group
                        for j in range(4))):
            sample_trigger(trigger_cfg_effect="other_group_preserved")
        self.writes_since_tx = []

    def _sample_cache_final(self, tx: dict[str, Any]) -> None:
        info = tx["op_info"]
        family = info["family"]
        size_label = info["size_label"]
        resp = tx["final_dcache_resp"]
        to_int = tx["to_int"]
        has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
        if tx.get("lr_released"):
            sample_cache(cache_req_gate="lr_released")
        if (family in ("sc", "amo", "amocas_narrow", "amocas_q")
                and tx.get("first_hs_cycle") is not None
                and len(tx["stds"]) >= tx["required_stds"]):
            sample_cache(cache_req_gate="nonlr_after_data_valid")
        if resp is not None:
            if not tx["saw_replay_miss"] and not tx["saw_wait_miss"]:
                sample_cache(cache_resp_branch="direct_nonmiss")
            if tx["saw_replay_miss"]:
                sample_cache(cache_resp_branch="miss_replay")
            if tx["saw_wait_miss"]:
                sample_cache(cache_resp_branch="miss_wait")
            if tx["saw_replay_miss"] and tx["saw_wait_miss"]:
                sample_cache(cache_resp_branch="miss_replay_and_wait")
            exp_rob, exp_int = expected_writeback_counts(tx["fu_op_type"])
            if (len(tx["to_rob"]) == exp_rob
                    and len(tx["to_int"]) == exp_int):
                sample_cache(cache_resp_completion="finish_exactly_once")
            if tx["saw_wait_miss"]:
                wb_cycles = [e["cycle"] for e in tx["to_rob"]]
                wb_cycles += [e["cycle"] for e in to_int]
                if (wb_cycles and min(wb_cycles)
                        > tx["final_dcache_resp_cycle"]):
                    sample_cache(
                        cache_resp_completion=
                        "miss_hold_no_premature_writeback")
            if size_label is not None:
                sample_cache(
                    cache_resp_op_family=family,
                    cache_resp_size=size_label,
                )
            fr = tx["final_dtlb_resp"]
            if fr is not None:
                lane = fr["paddr"] & 0x7
                sample_cache(cache_resp_lane=lane)
                if size_label is not None:
                    sample_cache(cache_resp_size=size_label,
                                 cache_resp_lane=lane)
                if (not info["is_sc"]
                        and size_label in ("b", "h", "w", "d")):
                    sel = (resp["data"] >> (lane * 8)) & ((1 << 128) - 1)
                    nbits = {"b": 8, "h": 16, "w": 32, "d": 64}[size_label]
                    sign = ("negative"
                            if ((sel >> (nbits - 1)) & 1) else "positive")
                    sample_cache(cache_resp_sign=sign)
            if to_int:
                if info["is_sc"]:
                    src = "sc_full_low64"
                elif family == "amocas_q":
                    src = "q_full_128"
                else:
                    src = "nonsc_shift_ext"
                sample_cache(cache_resp_data_source=src)
        if family in ("lr", "sc"):
            paths = []
            if family == "lr":
                paths.append("lr_shift_ext")
            else:
                paths.append("sc_low64")
                if resp is not None:
                    paths.append("sc_id0_one" if (resp["id"] & 1)
                                 else "sc_id0_zero")
            for path in paths:
                if size_label is not None:
                    sample_cache(lrsc_op=family, lrsc_size=size_label,
                                 lrsc_data_path=path)
                else:
                    sample_cache(lrsc_op=family, lrsc_data_path=path)
            if family == "lr":
                if (tx.get("saw_block_lr_high")
                        and tx.get("lr_released") and has_req):
                    sample_cache(
                        lrsc_block_lr="lr_blocked_then_released")
                elif has_req and not tx.get("saw_block_lr_high"):
                    sample_cache(lrsc_block_lr="lr_unblocked")
            else:
                if tx.get("sc_block_lr_ignored_seen") and has_req:
                    sample_cache(lrsc_block_lr="sc_block_lr_ignored")

    def _sample_wb_final(self, tx: dict[str, Any]) -> None:
        info = tx["op_info"]
        family = info["family"]
        count_label = (
            "amocas_q_four" if family == "amocas_q"
            else "amocas_narrow_twice" if family == "amocas_narrow"
            else "normal_once"
        )
        int_count_label = (
            "amocas_q_twice" if family == "amocas_q"
            else "amocas_narrow_once" if family == "amocas_narrow"
            else "normal_once"
        )
        rob = tx["to_rob"][0] if tx["to_rob"] else None
        if rob is not None:
            bits = _bits_from_event(rob)
            has_req = bool(tx["dcache_hs"]) or bool(tx["dcache_reqs_obs"])
            if has_req:
                path = "normal_cache_finish"
            elif bits.get(3, 0):
                path = "breakpoint_skip_finish"
            elif any(bits.values()):
                path = "exception_skip_finish"
            else:
                path = "normal_cache_finish"
            sample_wb(rob_wb_count=count_label, rob_wb_path=path)
            trig = rob.get("trigger")
            if trig == 0xF:
                sample_wb(rob_wb_trigger="none_0xF")
            elif trig == 1:
                sample_wb(rob_wb_trigger="action1_0x1")
            elif trig == 0xA:
                sample_wb(rob_wb_trigger="actionA_0xA")
            sample_wb(rob_wb_is_mmio=(
                "mmio" if rob.get("isMMIO") == 1 else "not_mmio"))
        to_int = tx["to_int"]
        for idx, ev in enumerate(to_int):
            if idx == 0:
                pdest_label = (
                    "pdest1" if ev["pdest"] == tx["sta_accepts"][0]["pdest"]
                    else None)
                src_label = "low64_s_finish"
            else:
                pdest_label = (
                    "pdest2" if len(tx["sta_accepts"]) > 1
                    and ev["pdest"] == tx["sta_accepts"][1]["pdest"]
                    else None)
                src_label = "high64_s_finish2"
            kwargs: dict[str, Any] = {
                "int_wb_count": int_count_label,
                "int_wb_data_source": src_label,
            }
            if pdest_label is not None:
                kwargs["int_wb_pdest"] = pdest_label
            sample_wb(**kwargs)
        if family == "amocas_q" and len(to_int) >= 2:
            high = to_int[1]["data"] & MASK64
            sample_cache(cache_resp_q_high=(
                "high64_zero" if high == 0 else "high64_nonzero"))
        if tx.get("extra_wb_silent"):
            sample_wb(int_wb_extra_idle="extra_wb_silent")

    def _sample_reset_after_tx(self, tx: dict[str, Any]) -> None:
        ctx = self.reset_ctx
        if ctx is None:
            return
        rob = tx["to_rob"][0] if tx["to_rob"] else None
        if rob is None:
            return
        bits = _bits_from_event(rob)
        kinds = ctx["kinds"]
        sampled = ctx["sampled_cleared"]
        if "after_exception" in kinds:
            if (not any(bits.values())
                    and "no_stale_exception_bits" not in sampled):
                sample_reset(
                    reset_kind="after_exception",
                    reset_cleared_state="no_stale_exception_bits",
                )
                sampled.add("no_stale_exception_bits")
        if "after_trigger_cfg" in kinds:
            if (rob.get("trigger") == 0xF and not bits.get(3, 0)
                    and "trigger_0xF_after_reset" not in sampled):
                sample_reset(
                    reset_kind="after_trigger_cfg",
                    reset_cleared_state="trigger_0xF_after_reset",
                )
                sampled.add("trigger_0xF_after_reset")
            fr = tx["final_dtlb_resp"]
            fullva = (fr["fullva"] if fr is not None
                      else tx["sta_accepts"][0]["src0"])
            is_lr = tx["op_info"]["is_lr"]
            is_sc = tx["op_info"]["is_sc"]
            matches = False
            for j, cfg in enumerate(ctx["pre_cfgs"]):
                if not ctx["pre_written"][j]:
                    continue
                if not trigger_cmp(fullva, cfg["tdata2"],
                                   cfg["match_type"]):
                    continue
                branch_ok = (
                    ((not is_lr) and bool(cfg["store"]))
                    or ((not is_sc) and bool(cfg["load"]))
                )
                if branch_ok:
                    matches = True
                    break
            if (matches and rob.get("trigger") == 0xF
                    and not bits.get(3, 0)
                    and "enable_vec_cleared_no_hit" not in sampled):
                sample_reset(
                    reset_kind="after_trigger_cfg",
                    reset_cleared_state="enable_vec_cleared_no_hit",
                )
                sampled.add("enable_vec_cleared_no_hit")
        self.reset_ctx = None
