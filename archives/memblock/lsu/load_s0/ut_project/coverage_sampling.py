"""Single-consume-path coverage sampling and full independent comparison.

The environment snapshot consumer calls :func:`observe_and_sample` after the
protocol checker observes each rising-edge snapshot.  The function first
compares every valid-phase output field against the independent reference
oracle and then classifies the already-compared observation into the formal
LoadUnitS0 cover groups.  A bin is therefore only sampled after the
corresponding field has been independently checked.

Valid-phase gating:
* reset cycles only record reset-specific legal/reg bins; transaction outcome
  groups are not sampled because pipeOut is asynchronously cleared.
* payload/output groups are sampled only in their valid phase.
* perf levels are sampled only when the two-flop history is known (not during
  reset or the first two post-reset cycles).
* sentinel values ("n/a", -1) match no bin.
"""

from __future__ import annotations

from typing import Any

from env.monitor import snapshot_value
import coverage as cov
from reference_oracle import compute_cycle, check_snapshot

_SOURCE_BIN = {
    "unalign_tail": "unalignTail",
    "replay_hi": "replayHi",
    "fast_replay": "fastReplay",
    "replay_lo": "replayLo",
    "ldin": "ldin",
}

_PHYSICAL_BIN = {
    "unalign_tail": "unalignTail",
    "replay": "replay",
    "fast_replay": "fastReplay",
    "ldin": "ldin",
}


def _source_bin(source: str | None) -> str:
    if source is None:
        return "n/a"
    return _SOURCE_BIN.get(source, "n/a")


def _active_tlb_sources(model: Any) -> tuple[str, ...]:
    names = []
    if model.state.lanes["unalign_tail"].valid:
        names.append("unalignTail")
    if model.replay_hi_valid:
        names.append("replayHi")
    if model.replay_lo_valid:
        names.append("replayLo")
    if model.state.lanes["ldin"].valid:
        names.append("ldin")
    return tuple(names)


def _forward_outcome(replay_valid: int, entrance_bit1: int, field: int, gate_hi: int,
                     dcache_ready: int) -> str:
    if not (replay_valid and entrance_bit1 and field):
        return "not_requested"
    if gate_hi:
        return "fired"
    if not dcache_ready:
        return "blocked_ready0"
    # Higher-priority lane blocked replayHi; no forward fired and no dedicated bin.
    return "not_requested"


class CoverageSampler:
    """Sample formal groups after comparison in the single consumer path."""

    def __init__(self, recorder: Any, *, skip_post_reset: int = 2) -> None:
        self.recorder = recorder
        self.skip_post_reset = skip_post_reset
        self._prev_model: Any | None = None
        self._last_reset_tick: int | None = None
        self.sampled_cycles = 0

    def observe(self, snapshot: Any, model: Any) -> None:
        rec = self.recorder
        if rec is None:
            return
        tick = int(model.state.tick)
        reset = bool(model.state.reset)
        dcache_ready = int(model.state.dcache_req_ready)
        lanes = model.state.lanes
        unalign = lanes["unalign_tail"]
        replay = lanes["replay"]
        fast = lanes["fast_replay"]
        ldin = lanes["ldin"]
        unalign_valid = int(unalign.valid)
        replay_valid = int(replay.valid)
        fast_valid = int(fast.valid)
        ldin_valid = int(ldin.valid)
        entrance_bit1 = (replay.bits["entrance"] >> 1) & 1
        any_valid = int(bool(unalign_valid or replay_valid or fast_valid or ldin_valid))
        active_lane_count = sum(
            1 for lane in (unalign_valid, replay_valid, fast_valid, ldin_valid) if lane
        )

        # Perf two-flop history check (two-level delay relative to post-edge
        # snapshots: snapshot t reflects event from tick t-1).
        history_known = self._prev_model is not None
        if reset:
            self._last_reset_tick = tick
        if self._last_reset_tick is not None and tick <= self._last_reset_tick + self.skip_post_reset:
            history_known = False
        if history_known:
            prev = self._prev_model
            exp0 = int(prev.pipe_in_valid)
            exp1 = int(prev.arb_valid & (1 - int(prev.state.dcache_req_ready)))
            act0 = snapshot_value(snapshot, "outputs.perf.perf_0")
            act1 = snapshot_value(snapshot, "outputs.perf.perf_1")
            if act0 != exp0:
                raise AssertionError(
                    f"tick {tick}: perf_0 expected {exp0} (two-flop delayed pipeIn_valid), actual {act0}"
                )
            if act1 != exp1:
                raise AssertionError(
                    f"tick {tick}: perf_1 expected {exp1} (two-flop delayed backpressure event), actual {act1}"
                )
            perf0_level = "level_1" if act0 else "level_0"
            perf1_level = "level_1" if act1 else "level_0"
        else:
            perf0_level = "n/a"
            perf1_level = "n/a"

        if reset:
            # Only reset-domain points are sampled on reset cycles.
            rec.sample_reg(
                pipeout_event="reset_clear",
                perf0_level=perf0_level,
                perf1_level=perf1_level,
                lrqalloc_class="n/a",
            )
            rec.sample_legal(
                accepted_lane="n/a",
                handshake_state="n/a",
                reset_context=cov.reset_context_class(1, any_valid, dcache_ready),
                lane_valid_count="n/a",
            )
            self._prev_model = model
            self.sampled_cycles += 1
            return

        # --- lane group (pipeOut valid phase) ---
        if model.pipe_in_valid:
            selected = _source_bin(model.arb_source)
            if selected == "ldin":
                ldin_bits = ldin.bits
                addr_class = cov.ldin_addr_class(ldin_bits["src_0"], ldin_bits["imm"])
                ldin_size = int((ldin_bits["fuOpType"] >> 1) & 0x7)
                opcode_class = cov.ldin_opcode_class(ldin_bits["fuOpType"])
            else:
                addr_class = "n/a"
                ldin_size = -1
                opcode_class = "n/a"
            rec.sample_lane(
                selected_source=selected,
                ldin_addr_class=addr_class,
                ldin_size=ldin_size,
                ldin_opcode_class=opcode_class,
                lane_contention="multi_lane" if active_lane_count > 1 else "single_lane",
            )

        # --- order group (valid replay only) ---
        if replay_valid:
            ring_rel = cov.ring_relation_class(
                ldin_valid,
                replay.bits["uop_lqIdx_flag"],
                replay.bits["uop_lqIdx_value"],
                ldin.bits["lqIdx_flag"],
                ldin.bits["lqIdx_value"],
            )
            replay_ready = int(model.expected["ready.replay"])
            ring_greater = int(bool(model.ring_is_younger)) if ldin_valid else 0
            rec.sample_order(
                replay_entrance_class="hi" if entrance_bit1 else "lo",
                ring_relation=ring_rel,
                replay_outcome=cov.replay_outcome_class(
                    entrance_bit1, replay_ready, ldin_valid, ring_greater
                ),
                ready_care_class="valid_ready_high" if replay_ready else "valid_ready_low",
            )

        # --- arb group (every non-reset cycle) ---
        active_sources = []
        if unalign_valid:
            active_sources.append("unalignTail")
        if replay_valid:
            active_sources.append("replayHi" if entrance_bit1 else "replayLo")
        if fast_valid:
            active_sources.append("fastReplay")
        if ldin_valid:
            active_sources.append("ldin")
        if not model.arb_valid:
            arb_outcome = "idle"
        elif dcache_ready:
            arb_outcome = "accepted_winner"
        else:
            arb_outcome = "backpressure_no_accept"
        rec.sample_arb(
            request_vector=cov.request_vector_label(
                unalign_valid, replay_valid, entrance_bit1, fast_valid, ldin_valid
            ),
            priority_winner=cov.priority_winner_label(active_sources),
            arb_outcome=arb_outcome,
            blocked_source=cov.blocked_source_class(active_sources),
        )

        # --- align group (accepted pipeOut transaction) ---
        if model.pipe_in_valid:
            rec.sample_align(
                align_result="aligned" if model.align_bit else "unaligned",
                align_size=int(model.arb_view["size"]),
                align_offset_class=cov.align_offset_class(int(model.arb_view["vaddr"])),
                no_align_check_kind=cov.no_align_check_kind(
                    model.always_unalign, model.instr_type_bit2
                ),
                cross_bank_class=cov.cross_bank_class(model.no_align_check, model.up_bound),
            )

        # --- is128 group (combinational, ready independent) ---
        rec.sample_is128(
            is128_value="is128_1" if model.is128_req else "is128_0",
            is128_branch=cov.is128_branch_class(
                unalign_valid, model.arb_valid, model.no_align_check,
                model.up_bound, model.bound_vaddr,
            ),
            is128_ready_phase=cov.is128_ready_phase_class(unalign_valid, dcache_ready),
        )

        # --- tlb group ---
        tlb_sources = _active_tlb_sources(model)
        tlb_valid = int(model.expected["tlb_req.valid"])
        if tlb_valid:
            tlb_outcome = "tlb_valid"
        elif tlb_sources and not dcache_ready:
            tlb_outcome = "backpressure_suppressed"
        elif fast_valid and not tlb_sources:
            tlb_outcome = "fastreplay_only_no_tlb"
        else:
            tlb_outcome = "idle_or_masked"
        if tlb_valid:
            hyper_class = cov.tlb_hyper_class(model.tlb_fu_op_type)
            prefetch_class = cov.tlb_prefetch_class(
                model.instr_type_bit2, model.pft_type_bit1, model.pft_coh
            )
        else:
            hyper_class = "n/a"
            prefetch_class = "n/a"
        rec.sample_tlb(
            tlb_valid_source=cov.tlb_valid_source_class(tlb_sources),
            tlb_vaddr_chain=cov.tlb_vaddr_chain_class(tlb_sources),
            tlb_outcome=tlb_outcome,
            tlb_hyper_class=hyper_class,
            tlb_prefetch_class=prefetch_class,
            tlb_cross_lane_class=cov.tlb_cross_lane_class(
                tlb_sources, fast_valid, ldin_valid
            ),
        )

        # --- dcache group ---
        dcache_outcome = cov.dcache_outcome_class(
            model.arb_valid, model.instr_type_bit2,
            model.pft_type_bit0, model.uncache_replay,
        )
        if dcache_outcome == "issued":
            dcache_cmd = cov.dcache_cmd_class(model.instr_type_bit2, model.pft_coh)
            dcache_instrtype = cov.dcache_instrtype_class(model.instr_type_bit2)
            dcache_lane = _source_bin(model.arb_source)
            dcache_phase = "ready1_issued" if dcache_ready else "ready0_held"
        else:
            dcache_cmd = "n/a"
            dcache_instrtype = "n/a"
            dcache_lane = "n/a"
            dcache_phase = "not_issued"
        rec.sample_dcache(
            dcache_outcome=dcache_outcome,
            dcache_cmd_class=dcache_cmd,
            dcache_instrtype_class=dcache_instrtype,
            dcache_lane_source=dcache_lane,
            dcache_ready_phase=dcache_phase,
        )

        # --- fwd group ---
        replay_uncache = int(replay.bits["uncacheReplay"])
        replay_dchannel = int(replay.bits["forwardDChannel"])
        gate_hi = int(model.replay_hi_valid & model.in1_ready)
        bypass_valid = int(model.expected["uncache_bypass_req.valid"])
        if bypass_valid:
            if replay_uncache and replay.bits["ncReplay"]:
                bypass_kind = "nc"
            elif replay_uncache:
                bypass_kind = "mmio"
            else:
                bypass_kind = "none"
        else:
            bypass_kind = "none"
        replay_field_any = int(bool(replay_uncache or replay_dchannel))
        # ldin has no forwardDChannel/uncacheReplay inputs in this generated
        # top; a valid ldin request is classified here to prove it does not
        # trigger the replay-only forward outputs.
        ldin_field = 1 if ldin_valid else 0
        rec.sample_fwd(
            sqsb_source=_source_bin(model.arb_source) if model.arb_valid else "none",
            sqsb_valid_class=(
                "sqsb_valid_1" if model.expected["sq_sb_forward_req.valid"] else "sqsb_valid_0"
            ),
            uncache_forward_outcome=_forward_outcome(
                replay_valid, entrance_bit1, replay_uncache, gate_hi, dcache_ready
            ),
            dchannel_forward_outcome=_forward_outcome(
                replay_valid, entrance_bit1, replay_dchannel, gate_hi, dcache_ready
            ),
            bypass_kind=bypass_kind,
            forward_gate_source=cov.forward_gate_class(
                replay_valid, entrance_bit1, replay_field_any, gate_hi,
                ldin_valid, ldin_field,
            ),
        )

        # --- wakeup group ---
        wakeup_valid = int(model.expected["wakeup.valid"])
        if wakeup_valid:
            if model.need0:
                wakeup_winner = "need0"
            elif model.need1:
                wakeup_winner = "need1"
            elif model.need2:
                wakeup_winner = "need2"
            elif model.need3:
                wakeup_winner = "need3"
            else:
                wakeup_winner = "needScalar"
        else:
            wakeup_winner = "none"
        rec.sample_wakeup(
            wakeup_class=cov.wakeup_class(
                wakeup_valid, model.need_any, model.cross_bank, model.nonscalar_accepted
            ),
            wakeup_winner=wakeup_winner,
        )

        # --- reg group (non-reset cycle) ---
        higher_valid = int(bool(
            unalign_valid or model.replay_hi_valid or fast_valid or model.replay_lo_valid
        ))
        rec.sample_reg(
            pipeout_event=cov.pipeout_event_class(0, model.arb_valid, dcache_ready),
            perf0_level=perf0_level,
            perf1_level=perf1_level,
            lrqalloc_class=cov.lrqalloc_class(
                ldin_valid, int(ldin.bits["fuOpType"] & 1), higher_valid, dcache_ready
            ),
        )

        # --- legal group ---
        accepted_bin = "none"
        for lane_name, lane_state in (
            ("unalign_tail", unalign), ("replay", replay),
            ("fast_replay", fast), ("ldin", ldin),
        ):
            if lane_state.valid and snapshot_value(snapshot, f"outputs.ready.{lane_name}"):
                accepted_bin = _PHYSICAL_BIN[lane_name]
                break
        if active_lane_count == 0:
            lane_count_bin = "zero"
        elif active_lane_count == 1:
            lane_count_bin = "single"
        else:
            lane_count_bin = "multi"
        rec.sample_legal(
            accepted_lane=accepted_bin,
            handshake_state=cov.handshake_state_class(any_valid, dcache_ready),
            reset_context=cov.reset_context_class(0, any_valid, dcache_ready),
            lane_valid_count=lane_count_bin,
        )

        # --- obs group: exported output groups compared in their valid phase ---
        if model.expected["pipe_out.valid"] == 1:
            rec.sample_obs(observed_output_group="pipeout", observation_mode="pipeout_valid_gated")
        if model.expected["tlb_req.valid"] == 1:
            rec.sample_obs(observed_output_group="tlb", observation_mode="comb_valid_gated")
        if model.expected["dcache_req.valid"] == 1:
            rec.sample_obs(observed_output_group="dcache", observation_mode="comb_valid_gated")
        if model.expected["sq_sb_forward_req.valid"] == 1:
            rec.sample_obs(observed_output_group="sqsb", observation_mode="comb_valid_gated")
        if (model.expected["uncache_forward_req.valid"] == 1
                or model.expected["mshr_forward_req.valid"] == 1
                or model.expected["tld_forward_req.valid"] == 1):
            rec.sample_obs(
                observed_output_group="uncache_mshr_tld_forward",
                observation_mode="comb_valid_gated",
            )
        if model.expected["uncache_bypass_req.valid"] == 1:
            rec.sample_obs(observed_output_group="bypass", observation_mode="comb_valid_gated")
        if model.expected["wakeup.valid"] == 1:
            rec.sample_obs(observed_output_group="wakeup", observation_mode="comb_valid_gated")
        if model.expected["lrq_alloc.valid"] == 1:
            rec.sample_obs(observed_output_group="lrqalloc", observation_mode="comb_valid_gated")
        rec.sample_obs(observed_output_group="is128", observation_mode="comb_ready_independent")

        self._prev_model = model
        self.sampled_cycles += 1


def observe_and_sample(snapshot: Any, sampler: CoverageSampler | None) -> Any:
    """Compare every snapshot against the oracle, then sample coverage bins."""
    model = compute_cycle(snapshot)
    if sampler is not None:
        check_snapshot(snapshot, model)
        sampler.observe(snapshot, model)
    return model
