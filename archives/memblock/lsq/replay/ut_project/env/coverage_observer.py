"""Transaction-level functional coverage observer for LoadQueueReplay.

The observer is invoked from LoadQueueReplayEnv._step_once immediately after the
protocol checker and the independent transaction ledger have processed the
current rising-edge snapshot.  All coverage snapshots are derived from the real
DUT pins and the independent ledger/input history; DUT internal registers are
never read.  The payload group is sampled only after the full field-by-field
replay payload comparison succeeded for that fire.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import coverage as cov
from .transactions import (
    CAUSE_BC,
    CAUSE_DM,
    CAUSE_DR,
    CAUSE_FF,
    CAUSE_MA,
    CAUSE_NK,
    CAUSE_RAR,
    CAUSE_RAW,
    CAUSE_SMF,
    CAUSE_TM,
    CAUSE_UNCACHE,
    CAUSE_WF,
    LQ_ENTRIES,
    LqrTransactionLedger,
    SqPtr,
    assert_replay_payload,
    expected_replay_payload,
)

SIZE = 36
SQ_HALF = 128
SQ_MOD = 256
SQ_PHYSICAL = 64
LQ_MOD = 2 * LQ_ENTRIES
LQ_HALF = LQ_ENTRIES

HIGH_CAUSES = frozenset((CAUSE_DM, CAUSE_FF, CAUSE_UNCACHE))
DIRECT_CAUSES = frozenset((CAUSE_DR, CAUSE_WF, CAUSE_BC, CAUSE_NK))


def _lq_total(ptr: Any) -> int:
    return int(ptr.flag) * LQ_ENTRIES + int(ptr.value)


def _lq_is_after(a: Any, b: Any) -> bool:
    delta = (_lq_total(a) - _lq_total(b)) % LQ_MOD
    return 0 < delta < LQ_HALF


def _lq_delta(a: Any, b: Any) -> int:
    return (_lq_total(a) - _lq_total(b)) % LQ_MOD


def _sq_total(ptr: Any) -> int:
    return int(ptr.first_flag) * 128 + int(ptr.second_flag) * 64 + int(ptr.value)


def _sq_total_tuple(first: int, second: int, value: int) -> int:
    return int(first) * 128 + int(second) * 64 + int(value)


def _sq_is_after(a: Any, b: Any) -> bool:
    delta = (_sq_total(a) - _sq_total(b)) % SQ_MOD
    return 0 < delta < SQ_HALF


def _sq_not_after(a: Any, b: Any) -> bool:
    return not _sq_is_after(a, b)


def _sq_in_physical(sq: Any, deq: Any) -> bool:
    return ((_sq_total(sq) - _sq_total(deq)) % SQ_MOD) < SQ_PHYSICAL


def _sq_pin(sample: Any, prefix: str) -> SqPtr:
    return SqPtr(
        first_flag=sample.input(prefix + "_first_flag"),
        second_flag=sample.input(prefix + "_second_flag"),
        value=sample.input(prefix + "_value"),
    )


def _sq_hist_pin(inputs: Any, prefix: str) -> SqPtr:
    return SqPtr(
        first_flag=inputs.get(prefix + "_first_flag", 0),
        second_flag=inputs.get(prefix + "_second_flag", 0),
        value=inputs.get(prefix + "_value", 0),
    )


def _lq_pin(sample: Any, prefix: str):
    from .transactions import LqPtr

    return LqPtr(
        flag=sample.input(prefix + "_flag"),
        value=sample.input(prefix + "_value"),
    )


def _group(cause: int | None) -> str:
    return "high" if cause in HIGH_CAUSES else "low"


def _sq_eq_bits(first: int, second: int, value: int, sq: Any) -> bool:
    return (
        int(first) == int(sq.first_flag)
        and int(second) == int(sq.second_flag)
        and int(value) == int(sq.value)
    )


@dataclass
class SlotMeta:
    slot: int
    uid: Any
    alloc_cycle: int
    alloc_lane: int
    age_seq: int
    rob_former: int = 0
    live: bool = True
    pending: bool = True
    req: Any = None
    enq_cycle: int | None = None
    enq_kind: str | None = None
    cause: int | None = None
    need_rep: int = 0
    enq_count: int = 0
    refeed_count: int = 0
    mshr_id: int = 0
    fired_since_enq: bool = False
    first_fire_cycle: int | None = None
    last_fire_cycle: int | None = None
    cause_group_changed: bool = False
    cause_group: str | None = None
    old_cause: int | None = None
    # independent blocking model
    blocking: bool = True
    strict: int = 0
    block_sq: SqPtr | None = None
    tlb_id: int = 0
    miss_mshr: int = 0
    data_last_beat: int = 0
    pending_l2_delayed: bool = False
    unlocked_cycle: int | None = None
    # negative / idle controls attached to this blocked owner
    negatives: dict[str, dict[str, Any]] = field(default_factory=dict)
    idle_classes: set[str] = field(default_factory=set)
    ctm_blocked_cycles: int = 0
    ctm_stays_emitted: bool = False
    special_blocked: bool = False
    special_nonldwb_seen: int = 0
    # reuse / redirect bookkeeping
    reused: bool = False
    prior_uid: Any = None
    released_cycle: int | None = None
    released_by_redirect: bool = False


class TransactionCoverageObserver:
    """Derive formal transaction coverage snapshots from the real DUT path."""

    def __init__(self, groups: dict[str, Any], ledger: LqrTransactionLedger):
        self.groups = groups
        self.ledger = ledger
        self._samplers = {
            "lqr.admit.alloc": cov.sample_admit_alloc,
            "lqr.admit.owner": cov.sample_admit_owner,
            "lqr.select.order": cov.sample_select_order,
            "lqr.select.control": cov.sample_select_control,
            "lqr.cause.code": cov.sample_cause_code,
            "lqr.cause.unlock": cov.sample_cause_unlock,
            "lqr.cause.negative": cov.sample_cause_negative,
            "lqr.payload": cov.sample_payload,
            "lqr.redirect.cancel": cov.sample_redirect_cancel,
            "lqr.redirect.recycle": cov.sample_redirect_recycle,
            "lqr.special.mode": cov.sample_special_mode,
            "lqr.special.control": cov.sample_special_control,
            "lqr.idle.window": cov.sample_idle_window,
            "lqr.idle.negative": cov.sample_idle_negative,
        }
        self._reset_state()

    # -- state -------------------------------------------------------------

    def _reset_state(self) -> None:
        self.prev: Any = None
        self.hist: list[dict[str, Any]] = []
        self.meta: dict[int, SlotMeta] = {}
        self.live: set[int] = set()
        self.cycle = 0
        self.last_redirect: dict[str, Any] | None = None
        self._events: dict[str, Any] = {
            "alloc": {},
            "enq": {},
            "fires": [],
            "cancelled": [],
            "reset": False,
        }
        self._just_enqueued: set[int] = set()
        # selection / hold / cooldown history
        self.cooldown = [0, 0, 0]
        self.last_fire = [False, False, False]
        self.recovery_pending = [False, False, False]
        self.prev_winner: dict[int, int | None] = {}
        # allocation / recycle history
        self.released_prior: dict[int, tuple[Any, int]] = {}
        self.released_by_redirect: set[int] = set()
        self.slot_reuse_count: dict[int, int] = {i: 0 for i in range(SIZE)}
        self.full_pool_seen = False
        self.full_release_pending = False
        self.any_release_seen = False
        self.next_age_seq = 0
        self.recycle_events_pending: set[int] = set()
        # redirect bookkeeping
        self.redirect_survivors: set[int] = set()
        self.pending_absent: list[dict[str, Any]] = []
        # cause / dependency history
        self.pending_negative_emit: list[dict[str, Any]] = []
        # specialMode independent residency model
        self.special_counter = 0
        self.special_mode_reg = False
        self.special_head_inputs: dict[str, Any] | None = None
        self.special_exit_cause: str | None = None
        self.special_exit_info: dict[str, Any] | None = None
        self.special_saw_refeed = False
        self.special_entry_pending = False
        self.special_last_ldwb_fire: int | None = None
        self.premature_events: list[dict[str, Any]] = []
        # idle window bookkeeping
        self.empty_cycles = 0
        self.empty_window_open = False
        self.negative_window_classes: set[str] = set()
        self.negative_window_active = False
        self.negative_window_start_cycle = 0
        self.negative_window_ready_seen = False
        self.negative_window_no_valid = True
        self.negative_window_occupancy: tuple[int, int] | None = None
        self.negative_window_occupancy_same = True
        self.negative_window_outcomes: set[int] = set()
        self.negative_window_slot: int | None = None
        self.positive_pair_pending = False
        self.pending_old_uid_window = False
        self.negative_classes_pin_seen: set[str] = set()
        self.stale_feedback_seen = False
        self.valid0_switch_seen = False
        self.released_slot_quiet_seen = False
        self.initial_ready = True
        self.prev_special_pin = 0

    def _emit(self, name: str, **values: Any) -> None:
        self._samplers[name](self.groups[name], values)

    def _emit_variants(
        self, name: str, base: dict[str, Any], variants: dict[str, set]
    ) -> None:
        self._emit(name, **base)
        for field_name, values in variants.items():
            for value in values:
                if value == base[field_name]:
                    continue
                snap = dict(base)
                snap[field_name] = value
                self._emit(name, **snap)

    # -- small helpers -----------------------------------------------------

    def _prev_input(self, back: int, port: str, default: int = 0) -> int:
        if len(self.hist) < back:
            return default
        return int(self.hist[-back].get(port, default))

    def _prev_inputs(self, back: int) -> dict[str, Any] | None:
        if len(self.hist) < back:
            return None
        return self.hist[-back]

    def _cur_redirect(self, sample: Any) -> dict[str, Any] | None:
        if not sample.input("io_redirect_valid"):
            return None
        return {
            "valid": 1,
            "level": sample.input("io_redirect_bits_level"),
            "flag": sample.input("io_redirect_bits_robIdx_flag"),
            "value": sample.input("io_redirect_bits_robIdx_value"),
            "is_former": sample.input("io_redirect_bits_robIdx_isFormer"),
        }

    def _need_flush(self, meta: SlotMeta, redirect: dict[str, Any] | None) -> bool:
        if not redirect:
            return False
        return LqrTransactionLedger._rob_need_flush(
            meta.uid.rob_flag, meta.uid.rob_value, meta.rob_former, redirect
        )

    def _release_meta(
        self,
        slot: int,
        sample: Any,
        *,
        by_redirect: bool,
    ) -> None:
        meta = self.meta.get(slot)
        if meta is None:
            return
        was_full = len(self.live) >= SIZE
        meta.live = False
        meta.released_cycle = sample.cycle
        meta.released_by_redirect = by_redirect
        self.live.discard(slot)
        self.released_prior[slot] = (meta.uid, sample.cycle)
        if by_redirect:
            self.released_by_redirect.add(slot)
        self.any_release_seen = True
        if was_full:
            self.full_release_pending = True


    # -- main consumption path --------------------------------------------

    def observe(self, sample: Any) -> None:
        if sample.input("reset"):
            self._reset_state()
            self.prev = sample
            self.hist.append(dict(sample.inputs))
            if len(self.hist) > 8:
                self.hist.pop(0)
            self.cycle = sample.cycle
            return
        events = self.ledger.last_events
        self._events = events
        self.cycle = sample.cycle
        pre_live = set(self.live)
        cur_redirect = self._cur_redirect(sample)
        self._just_enqueued = set()
        self._observe_transitions(sample, cur_redirect)
        for response in events.get("fires", []):
            self._observe_fire(sample, response, events)
        for lane in sorted(events.get("enq", {})):
            ev = events["enq"][lane]
            if not ev.accepted:
                self._observe_rejected_enq(sample, ev, events)
                continue
            meta = self.meta.get(ev.slot)
            if meta is None:
                continue
            if ev.kind == "completion":
                self._observe_completion(sample, ev, meta)
            else:
                self._observe_accept(sample, ev, meta)
        cancelled = list(events.get("cancelled", []))
        self._observe_cancellations(sample, cancelled, pre_live, cur_redirect)
        self._observe_allocs(sample, events)
        self._observe_cycle(sample, events, cur_redirect, pre_live, cancelled)
        self._finish_cycle(sample, cur_redirect)

    # -- hold and cooldown -------------------------------------------------

    def _payload_same(self, prev: Any, sample: Any, lane: int) -> bool:
        from .transactions import REPLAY_PAYLOAD_FIELDS

        prefix = f"io_replay_{lane}_bits_"
        for name in REPLAY_PAYLOAD_FIELDS:
            port = prefix + name
            if prev.output(port) != sample.output(port):
                return False
        return True

    def _observe_transitions(self, sample: Any, cur_redirect: Any) -> None:
        prev = self.prev
        if prev is None:
            return
        hold_vals: set[int] = set()
        cd_vals: set[int] = set()
        for lane in range(3):
            pv = bool(prev.output(f"io_replay_{lane}_valid"))
            pr = bool(prev.input(f"io_replay_{lane}_ready"))
            cv = bool(sample.output(f"io_replay_{lane}_valid"))
            cr = bool(sample.input(f"io_replay_{lane}_ready"))
            ps = prev.output(f"io_replay_{lane}_bits_replayQueueIdx")
            cs = sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
            if pv and not pr:
                same = bool(cv and cs == ps and self._payload_same(prev, sample, lane))
                if same:
                    hold_vals.add(cov.HOLD_READY0_STABLE)
                meta = self.meta.get(ps)
                if cur_redirect is not None and meta is not None:
                    if self._need_flush(meta, cur_redirect) and not cv:
                        hold_vals.add(cov.HOLD_REDIRECT_CANCELS)
                    elif not self._need_flush(meta, cur_redirect) and same:
                        hold_vals.add(cov.HOLD_UNMATCHED_REDIRECT_KEEPS)
            prev_fire = bool(pv and pr)
            fire = bool(cv and cr)
            if prev_fire:
                if not cv:
                    hold_vals.add(cov.HOLD_FIRE_CLEARS)
                elif cs != ps:
                    hold_vals.add(cov.HOLD_FIRE_RELOADS)
            old = self.cooldown[lane]
            wrapped = False
            if self.last_fire[lane] and fire:
                wrapped = old == 15
                new = (old + 1) & 0xF
            elif old > 11:
                wrapped = old == 15
                new = (old + 1) & 0xF
            else:
                new = 0
            if 1 <= new <= 11:
                cd_vals.add(cov.COOLDOWN_BELOW)
            if new == 12:
                cd_vals.add(cov.COOLDOWN_AT_12)
            if wrapped:
                cd_vals.add(cov.COOLDOWN_WRAP_16)
            if 1 <= old <= 11 and new == 0:
                cd_vals.add(cov.COOLDOWN_INTERRUPT_ZERO)
            if prev_fire and old >= 12 and not cv:
                cd_vals.add(cov.COOLDOWN_S1_CLEARED)
            if self.recovery_pending[lane] and fire:
                cd_vals.add(cov.COOLDOWN_REDIRECT_RECOVERY)
                self.recovery_pending[lane] = False
            if cur_redirect is not None and old >= 12:
                self.recovery_pending[lane] = True
            self.cooldown[lane] = new
            self.last_fire[lane] = fire
        if hold_vals:
            base_hold = next(iter(hold_vals))
            self._emit_variants(
                "lqr.select.control",
                {
                    "event_domain": cov.SELECT_DOMAIN_HOLD,
                    "hold_state": base_hold,
                    "cooldown_state": cov.COOLDOWN_BELOW,
                },
                {"hold_state": hold_vals},
            )
        if cd_vals:
            base_cd = next(iter(cd_vals))
            self._emit_variants(
                "lqr.select.control",
                {
                    "event_domain": cov.SELECT_DOMAIN_COOLDOWN,
                    "hold_state": cov.HOLD_READY0_STABLE,
                    "cooldown_state": base_cd,
                },
                {"cooldown_state": cd_vals},
            )

    # -- fire path ---------------------------------------------------------

    def _observe_fire(self, sample: Any, response: Any, events: dict) -> None:
        slot = response.replay_queue_idx
        lane = response.lane
        meta = self.meta.get(slot)
        if meta is None:
            return
        if meta.req is not None and meta.need_rep == 1:
            expected = expected_replay_payload(
                meta.req, slot, stored_mshr_id=meta.mshr_id
            )
            assert_replay_payload(response, expected, slot=slot, lane=lane)
            self._sample_payload(meta, response)
        self._emit("lqr.admit.owner", owner_lifecycle_event=cov.OWNER_REPLAY_HANDSHAKE)
        self._sample_select_order_event(sample, lane, slot, events)
        self._sample_special_control_fire(sample, meta, lane)
        if meta.reused:
            self._emit(
                "lqr.redirect.recycle",
                recycle_event=cov.RECYCLE_NO_OLD_IDENTITY,
            )
        self._close_idle_window_on_fire(sample, meta)
        meta.fired_since_enq = True
        meta.first_fire_cycle = meta.first_fire_cycle
        if meta.first_fire_cycle is None:
            meta.first_fire_cycle = sample.cycle
        meta.last_fire_cycle = sample.cycle
        self.prev_winner[lane] = slot
        if slot in self.redirect_survivors:
            self.redirect_survivors.discard(slot)

    def _sample_payload(self, meta: SlotMeta, response: Any) -> None:
        req = meta.req
        uop = req.uop
        isvec = int(req.isvec)
        size = (int(uop.fu_op_type) >> 1) & 0x7
        size_class = min(size, 4)
        cross = ((int(req.vaddr) & 0xF) + (1 << size)) > 16
        aligned = int(req.aligned_type)
        if aligned <= 1:
            vec_class = cov.VECTOR_ALIGNED_LOW
        elif aligned <= 3:
            vec_class = cov.VECTOR_ALIGNED_MID
        else:
            vec_class = cov.VECTOR_ALIGNED_HIGH
        exc_bits = (
            uop.exception_vec_23,
            uop.exception_vec_19,
            uop.exception_vec_15,
            uop.exception_vec_7,
            uop.exception_vec_6,
        )
        exc = (
            cov.EXC_NONZERO_CLEARED
            if any(int(b) for b in exc_bits)
            else cov.EXC_ZERO_TO_ZERO
        )
        entrance = (
            cov.ENTRANCE_HIGH_0X02
            if response.field("entrance") == 0x02
            else cov.ENTRANCE_DEFAULT_0X08
        )
        forward = cov.FLAG_SET if response.field("forwardDChannel") else cov.FLAG_CLEAR
        uncache = cov.FLAG_SET if response.field("uncacheReplay") else cov.FLAG_CLEAR
        nc = cov.FLAG_SET if response.field("ncReplay") else cov.FLAG_CLEAR
        self._emit(
            "lqr.payload",
            data_kind=cov.PAYLOAD_KIND_VECTOR if isvec else cov.PAYLOAD_KIND_SCALAR,
            instr_type=cov.INSTR_TYPE_VECTOR if isvec else cov.INSTR_TYPE_SCALAR,
            scalar_size_class=size_class,
            scalar_mask_derivation=(
                cov.SCALAR_MASK_CROSS_16B if cross else cov.SCALAR_MASK_ALIGNED
            ),
            vector_aligned_type_class=vec_class,
            mask_source=cov.MASK_SOURCE_VECTOR if isvec else cov.MASK_SOURCE_SCALAR,
            exception_vec_cleared=exc,
            entrance_value=entrance,
            forward_d_channel=forward,
            uncache_replay=uncache,
            nc_replay=nc,
            uop_subset_preserved=1,
            vaddr_fullva_derived=1,
            mshr_id_preserved=1,
            replay_queue_idx_matches_slot=1,
        )


    # -- selection order sampling -----------------------------------------

    def _window_relation(self, sample: Any, meta: SlotMeta) -> tuple[int, bool]:
        if meta.req is None:
            return cov.WINDOW_OUTSIDE, False
        lq = meta.req.lq_idx
        ld = _lq_pin(sample, "io_ldWbPtr")
        delta = _lq_delta(lq, ld)
        if delta == 0:
            val = cov.WINDOW_EXACT
        elif delta == 1:
            val = cov.WINDOW_PLUS1
        elif delta == 2:
            val = cov.WINDOW_PLUS2
        elif delta == 3:
            val = cov.WINDOW_PLUS3
        else:
            val = cov.WINDOW_OUTSIDE
        wrap = bool(0 < delta <= 3 and int(lq.value) < int(ld.value))
        return val, wrap

    def _eligible_others(self, meta: SlotMeta) -> list[SlotMeta]:
        bank = meta.slot % 3
        out = []
        for other in self.meta.values():
            if other.slot == meta.slot or not other.live:
                continue
            if other.slot % 3 != bank:
                continue
            if other.pending or other.req is None or other.need_rep != 1:
                continue
            if other.blocking or other.fired_since_enq:
                continue
            out.append(other)
        return out

    def _sample_select_order_event(
        self, sample: Any, lane: int, slot: int, events: dict
    ) -> None:
        meta = self.meta.get(slot)
        if meta is None:
            return
        fires = events.get("fires", [])
        valid = [bool(sample.output(f"io_replay_{i}_valid")) for i in range(3)]
        ready = [bool(sample.input(f"io_replay_{i}_ready")) for i in range(3)]
        blocked = [i for i in range(3) if valid[i] and not ready[i]]
        parallel: set[int] = set()
        if len(fires) == 3:
            parallel.add(cov.PARALLEL_THREE_LANES)
        elif len(fires) == 2:
            parallel.add(cov.PARALLEL_TWO_LANES)
        elif len(fires) == 1 and not blocked:
            parallel.add(cov.PARALLEL_SINGLE_FIRE)
        if fires and blocked:
            parallel.add(cov.PARALLEL_BACKPRESSURE_OTHER_PROGRESS)
        if len(blocked) == 3 and not fires:
            parallel.add(cov.PARALLEL_ALL_BACKPRESSURED)
        if not parallel:
            parallel.add(cov.PARALLEL_SINGLE_FIRE)
        cands = self._eligible_others(meta)
        group = _group(meta.cause)
        prio: set[int] = {
            cov.PRIORITY_HIGH if group == "high" else cov.PRIORITY_LOW
        }
        if group == "high":
            for other in cands:
                if _group(other.cause) == "low" and other.age_seq < meta.age_seq:
                    prio.add(cov.PRIORITY_HIGH_OVER_OLDER_LOW)
                    break
        if meta.cause_group_changed:
            for other in cands:
                if _group(other.cause) != group:
                    prio.add(cov.PRIORITY_FLIP_CHANGES_WINNER)
                    break
        win, wrap = self._window_relation(sample, meta)
        window_vals: set[int] = {win}
        if wrap:
            window_vals.add(cov.WINDOW_RING_WRAP)
        window_class = (
            "exact"
            if win == cov.WINDOW_EXACT
            else ("older" if win in (cov.WINDOW_PLUS1, cov.WINDOW_PLUS2, cov.WINDOW_PLUS3) else "other")
        )
        for other in cands:
            owin, _ = self._window_relation(sample, other)
            oclass = (
                "exact"
                if owin == cov.WINDOW_EXACT
                else ("older" if owin in (cov.WINDOW_PLUS1, cov.WINDOW_PLUS2, cov.WINDOW_PLUS3) else "other")
            )
            if (
                oclass == window_class
                and window_class in ("exact", "older")
                and meta.slot < other.slot
            ):
                window_vals.add(cov.WINDOW_SAME_MASK_LOW_INDEX)
                break
        same_class = []
        for other in cands:
            owin, _ = self._window_relation(sample, other)
            oclass = (
                "exact"
                if owin == cov.WINDOW_EXACT
                else ("older" if owin in (cov.WINDOW_PLUS1, cov.WINDOW_PLUS2, cov.WINDOW_PLUS3) else "other")
            )
            if _group(other.cause) == group and oclass == window_class:
                same_class.append(other)
        age_vals: set[int] = set()
        if all(meta.age_seq <= other.age_seq for other in same_class):
            age_vals.add(cov.AGE_OLDER_FIRST)
        for other in same_class:
            if (
                other.alloc_cycle == meta.alloc_cycle
                and meta.alloc_lane < other.alloc_lane
                and meta.age_seq < other.age_seq
            ):
                age_vals.add(cov.AGE_SAME_CYCLE_PORT_ORDER)
                break
        if meta.refeed_count > 0:
            for other in same_class:
                if other.age_seq > meta.age_seq:
                    age_vals.add(cov.AGE_REFEEDBACK_KEEPS)
                    break
        for other in same_class:
            if other.age_seq > meta.age_seq and meta.slot > other.slot:
                age_vals.add(cov.AGE_SLOT_ORDER_NOT_AGE)
                break
        if not age_vals:
            age_vals.add(cov.AGE_OLDER_FIRST)
        base = {
            "selected_lane": lane,
            "bank_mapping": lane,
            "parallel_activity": next(iter(parallel)),
            "priority_group": next(iter(prio)),
            "window_relation": win,
            "age_order": next(iter(age_vals)),
        }
        self._emit_variants(
            "lqr.select.order",
            base,
            {
                "parallel_activity": parallel,
                "priority_group": prio,
                "window_relation": window_vals,
                "age_order": age_vals,
            },
        )

    def _sample_all_backpressured(self, sample: Any) -> None:
        valid = [bool(sample.output(f"io_replay_{i}_valid")) for i in range(3)]
        ready = [bool(sample.input(f"io_replay_{i}_ready")) for i in range(3)]
        if not all(valid[i] and not ready[i] for i in range(3)):
            return
        slot = sample.output("io_replay_0_bits_replayQueueIdx")
        meta = self.meta.get(slot)
        if meta is None:
            return
        self._sample_select_order_event(sample, 0, slot, {"fires": []})


    # -- enqueue / completion / rejection ---------------------------------

    def _observe_accept(self, sample: Any, ev: Any, meta: SlotMeta) -> None:
        req = ev.request
        old_group = meta.cause_group
        meta.old_cause = meta.cause
        meta.req = req
        meta.enq_cycle = sample.cycle
        meta.enq_kind = ev.kind
        meta.enq_count += 1
        if ev.kind == "refeed":
            meta.refeed_count += 1
        meta.need_rep = req.rep_info.need_rep if req is not None else 0
        meta.cause = req.rep_info.cause if req is not None else None
        meta.pending = False
        meta.fired_since_enq = False
        meta.blocking = True
        meta.unlocked_cycle = None
        meta.pending_l2_delayed = False
        meta.negatives = {}
        meta.idle_classes = set()
        meta.ctm_blocked_cycles = 0
        meta.ctm_stays_emitted = False
        meta.special_blocked = False
        meta.special_nonldwb_seen = 0
        if req is not None and req.handled_by_mshr:
            meta.mshr_id = req.rep_info.mshr_id
        new_group = _group(meta.cause) if meta.cause is not None else None
        meta.cause_group_changed = bool(
            old_group is not None and new_group != old_group
        )
        meta.cause_group = new_group
        self._just_enqueued.add(ev.slot)
        if ev.kind == "first_enqueue":
            self._emit(
                "lqr.admit.owner", owner_lifecycle_event=cov.OWNER_FIRST_ENQUEUE
            )
        else:
            self._emit(
                "lqr.admit.owner",
                owner_lifecycle_event=cov.OWNER_REFEEDBACK_NEED_REP1,
            )
            self._emit(
                "lqr.admit.owner",
                owner_lifecycle_event=cov.OWNER_REFEEDBACK_KEEPS_AGE,
            )
            self.special_saw_refeed = True
        if meta.cause is not None and 0 <= meta.cause <= 11:
            self._emit("lqr.cause.code", cause_code=meta.cause)
        if req is not None:
            self._init_blocking_on_enq(sample, meta, req, ev)

    def _observe_completion(self, sample: Any, ev: Any, meta: SlotMeta) -> None:
        self._emit(
            "lqr.admit.owner",
            owner_lifecycle_event=cov.OWNER_COMPLETION_RELEASE,
        )
        self._emit(
            "lqr.admit.owner", owner_lifecycle_event=cov.OWNER_NO_DUPLICATE_RELEASE
        )
        if meta.slot in self.redirect_survivors:
            self._emit(
                "lqr.redirect.cancel",
                redirect_state=cov.REDIRECT_STATE_SURVIVOR,
                cancel_outcome=cov.CANCEL_SURVIVOR_COMPLETED,
            )
            self.redirect_survivors.discard(meta.slot)
        self._release_meta(meta.slot, sample, by_redirect=False)

    def _observe_rejected_enq(self, sample: Any, ev: Any, events: dict) -> None:
        meta = self.meta.get(ev.slot)
        if ev.reason == "cancelled":
            states: set[int] = set()
            outcomes: set[int] = {cov.CANCEL_ENQ_REJECTED}
            if meta is not None:
                if meta.pending and meta.req is None:
                    states.add(cov.REDIRECT_STATE_PENDING)
                elif meta.fired_since_enq:
                    states.add(cov.REDIRECT_STATE_ISSUED)
                elif meta.blocking:
                    states.add(cov.REDIRECT_STATE_BLOCKED)
                else:
                    states.add(cov.REDIRECT_STATE_S0)
            states.add(cov.REDIRECT_STATE_CURRENT_MATCH)
            req = ev.request
            is_completion = bool(
                req is not None
                and req.is_load_replay == 1
                and req.rep_info.need_rep == 0
            )
            if is_completion and ev.slot in events.get("cancelled", []):
                outcomes.add(cov.CANCEL_RELEASE_OVERLAP_ONCE)
            base_state = next(iter(states))
            base_outcome = next(iter(outcomes))
            self._emit_variants(
                "lqr.redirect.cancel",
                {
                    "redirect_state": base_state,
                    "cancel_outcome": base_outcome,
                },
                {"redirect_state": states, "cancel_outcome": outcomes},
            )
        else:
            # Rejected feedback to a released/unallocated slot: stale identity.
            released_uids = {uid for uid, _ in self.released_prior.values()}
            if ev.uid in released_uids or ev.slot not in self.live:
                self.stale_feedback_seen = True
                self._open_negative_window(
                    sample,
                    None,
                    cov.NEG_INPUT_STALE_FEEDBACK_RELEASED,
                )
                self.released_slot_quiet_seen = True

    # -- redirect cancellation and recycle --------------------------------

    def _observe_cancellations(
        self,
        sample: Any,
        cancelled: list,
        pre_live: set,
        cur_redirect: Any,
    ) -> None:
        prev = self.prev
        for slot in cancelled:
            meta = self.meta.get(slot)
            if meta is None:
                continue
            states: set[int] = set()
            outcomes: set[int] = set()
            if meta.pending and meta.req is None:
                states.add(cov.REDIRECT_STATE_PENDING)
            elif meta.fired_since_enq:
                states.add(cov.REDIRECT_STATE_ISSUED)
            else:
                held = False
                if prev is not None:
                    for lane in range(3):
                        if (
                            prev.output(f"io_replay_{lane}_valid")
                            and prev.output(f"io_replay_{lane}_bits_replayQueueIdx")
                            == slot
                        ):
                            held = True
                if held:
                    states.add(cov.REDIRECT_STATE_S1_HELD)
                elif meta.blocking:
                    states.add(cov.REDIRECT_STATE_BLOCKED)
                else:
                    states.add(cov.REDIRECT_STATE_S0)
            cur_match = self._need_flush(meta, cur_redirect)
            last_match = self._need_flush(meta, self.last_redirect)
            if cur_match:
                states.add(cov.REDIRECT_STATE_CURRENT_MATCH)
            if last_match and not cur_match:
                states.add(cov.REDIRECT_STATE_LAST_MATCH)
            if (
                meta.alloc_cycle == sample.cycle - 1
                and last_match
                and not cur_match
            ):
                states.add(cov.REDIRECT_STATE_SAME_CYCLE_ALLOC)
            active = cur_redirect if cur_match else (
                self.last_redirect if last_match else None
            )
            if active is not None:
                if active["is_former"]:
                    states.add(cov.REDIRECT_STATE_FORMER)
                else:
                    states.add(cov.REDIRECT_STATE_LATTER)
                if active["value"] >= 0xFE or meta.uid.rob_flag != active["flag"]:
                    states.add(cov.REDIRECT_STATE_ROB_WRAP)
            if meta.first_fire_cycle is None:
                outcomes.add(cov.CANCEL_NO_REPLAY)
            if prev is not None:
                for lane in range(3):
                    if (
                        prev.output(f"io_replay_{lane}_valid")
                        and not prev.input(f"io_replay_{lane}_ready")
                        and prev.output(f"io_replay_{lane}_bits_replayQueueIdx")
                        == slot
                        and not sample.output(f"io_replay_{lane}_valid")
                    ):
                        outcomes.add(cov.CANCEL_S1_SUPPRESSED)
            outcomes.add(cov.CANCEL_RELEASE_ONCE)
            for neg_class, info in sorted(meta.negatives.items()):
                if info.get("hint") == "nonmshr":
                    self._emit(
                        "lqr.cause.negative",
                        negative_control=neg_class,
                        blocking_outcome=cov.BLOCK_NON_MSHR_STAYS,
                    )
                self._emit(
                    "lqr.cause.negative",
                    negative_control=neg_class,
                    blocking_outcome=cov.BLOCK_REDIRECT_CLEARS,
                )
            base_state = next(iter(states))
            base_outcome = next(iter(outcomes))
            self._emit_variants(
                "lqr.redirect.cancel",
                {"redirect_state": base_state, "cancel_outcome": base_outcome},
                {"redirect_state": states, "cancel_outcome": outcomes},
            )
            self.pending_absent.append(
                {
                    "slot": slot,
                    "uid": meta.uid,
                    "state": base_state,
                    "cycles": 0,
                    "quiet": True,
                }
            )
            self._emit(
                "lqr.admit.owner",
                owner_lifecycle_event=cov.OWNER_NO_DUPLICATE_RELEASE,
            )
            self._release_meta(slot, sample, by_redirect=True)
            self.redirect_survivors.discard(slot)
        if cur_redirect is not None:
            matched_any = any(
                self._need_flush(self.meta[s], cur_redirect)
                for s in pre_live
                if s in self.meta
            )
            alloc_match = False
            for ev in self._events.get("alloc", {}).values():
                former = sample.input(
                    f"io_alloc_{ev.lane}_bits_robIdx_isFormer"
                )
                if LqrTransactionLedger._rob_need_flush(
                    ev.uid.rob_flag,
                    ev.uid.rob_value,
                    former,
                    cur_redirect,
                ):
                    alloc_match = True
            survivors = [
                s
                for s in pre_live
                if s in self.meta
                and self.meta[s].live
                and s not in cancelled
                and not self._need_flush(self.meta[s], cur_redirect)
            ]
            self.redirect_survivors.update(survivors)
            rejected_cancel = any(
                (not ev.accepted and ev.reason == "cancelled")
                for ev in self._events.get("enq", {}).values()
            )
            if (
                not cancelled
                and not rejected_cancel
                and not matched_any
                and not alloc_match
            ):
                has_live = bool(survivors)
                if pre_live or has_live:
                    self._emit(
                        "lqr.redirect.cancel",
                        redirect_state=cov.REDIRECT_STATE_SURVIVOR,
                        cancel_outcome=cov.CANCEL_UNMATCHED_NO_EFFECT,
                    )
                    form = (
                        cov.REDIRECT_STATE_FORMER
                        if cur_redirect["is_former"]
                        else cov.REDIRECT_STATE_LATTER
                    )
                    self._emit(
                        "lqr.redirect.cancel",
                        redirect_state=form,
                        cancel_outcome=cov.CANCEL_UNMATCHED_NO_EFFECT,
                    )

    # -- allocation and recycle -------------------------------------------

    def _observe_allocs(self, sample: Any, events: dict) -> None:
        alloc_events = events.get("alloc", {})
        if not alloc_events:
            return
        lanes = sorted(alloc_events)
        if lanes == [0, 1, 2]:
            pattern = cov.ALLOC_PATTERN_THREE
        elif len(lanes) == 1:
            pattern = cov.ALLOC_PATTERN_SINGLE
        elif lanes == [0, 2]:
            pattern = cov.ALLOC_PATTERN_SPARSE_GAP
        else:
            pattern = cov.ALLOC_PATTERN_TWO
        slots = [alloc_events[lane].slot for lane in lanes]
        if len(slots) != len(set(slots)):
            return
        bands: set[int] = set()
        for slot in slots:
            if slot < 12:
                bands.add(cov.ALLOC_BAND_LOW)
            elif slot < 24:
                bands.add(cov.ALLOC_BAND_MID)
            else:
                bands.add(cov.ALLOC_BAND_HIGH)
        outcomes: set[int] = {cov.ALLOC_OUTCOME_DISTINCT}
        if pattern == cov.ALLOC_PATTERN_SPARSE_GAP:
            outcomes.add(cov.ALLOC_OUTCOME_SPARSE_SKIP)
        reused_any = False
        for lane in lanes:
            ev = alloc_events[lane]
            slot = ev.slot
            prior = self.released_prior.get(slot)
            prior_uid = prior[0] if prior is not None else None
            release_cycle = prior[1] if prior is not None else None
            reuse_count = self.slot_reuse_count.get(slot, 0)
            reused = prior_uid is not None and prior_uid != ev.uid
            if reused:
                reused_any = True
                reuse_count += 1
                self.slot_reuse_count[slot] = reuse_count
                self._emit(
                    "lqr.redirect.recycle",
                    recycle_event=cov.RECYCLE_REUSED_SLOT_NEW_UID,
                )
                self._emit(
                    "lqr.redirect.recycle",
                    recycle_event=cov.RECYCLE_PARTIAL_REFILL,
                )
                if self.full_release_pending:
                    self._emit(
                        "lqr.redirect.recycle",
                        recycle_event=cov.RECYCLE_FULL_POOL_REFILL,
                    )
                if slot in self.released_by_redirect:
                    self._emit(
                        "lqr.redirect.recycle",
                        recycle_event=cov.RECYCLE_REDIRECT_RELEASE,
                    )
                if release_cycle is not None and sample.cycle - release_cycle >= 2:
                    outcomes.add(cov.ALLOC_OUTCOME_REFILL_WAIT)
                if all(v >= 2 for v in self.slot_reuse_count.values()):
                    self._emit(
                        "lqr.redirect.recycle",
                        recycle_event=cov.RECYCLE_MULTI_ROUND,
                    )
            meta = SlotMeta(
                slot=slot,
                uid=ev.uid,
                alloc_cycle=sample.cycle,
                alloc_lane=lane,
                age_seq=self.next_age_seq,
                rob_former=sample.input(
                    f"io_alloc_{lane}_bits_robIdx_isFormer"
                ),
                reused=reused,
                prior_uid=prior_uid,
            )
            self.next_age_seq += 1
            self.meta[slot] = meta
            self.live.add(slot)
        self.full_release_pending = False
        if reused_any:
            outcomes.add(cov.ALLOC_OUTCOME_REUSE)
        post_count = len(self.live)
        cap_vals: set[int] = set()
        if 0 < post_count < SIZE:
            cap_vals.add(cov.CAPACITY_PARTIAL)
        if post_count >= SIZE:
            cap_vals.add(cov.CAPACITY_FULL_36)
            self.full_pool_seen = True
        if reused_any and self.any_release_seen:
            cap_vals.add(cov.CAPACITY_AFTER_RELEASE_REFILL)
        if not cap_vals:
            cap_vals.add(cov.CAPACITY_PARTIAL)
        for band in (bands or {cov.ALLOC_BAND_LOW}):
            base = {
                "alloc_lane_pattern": pattern,
                "alloc_slot_band": band,
                "alloc_outcome": next(iter(outcomes)),
                "capacity_state": next(iter(cap_vals)),
            }
            self._emit_variants(
                "lqr.admit.alloc",
                base,
                {"alloc_outcome": outcomes, "capacity_state": cap_vals},
            )
        completion = any(
            ev.accepted and ev.kind == "completion"
            for ev in events.get("enq", {}).values()
        )
        if events.get("cancelled") or completion:
            self._emit(
                "lqr.redirect.recycle",
                recycle_event=cov.RECYCLE_SAME_CYCLE_BOUNDARY,
            )


    # -- independent cause blocking model ---------------------------------

    def _emit_unlocks(self, meta: SlotMeta, paths: set[int]) -> None:
        for path in sorted(paths):
            self._emit("lqr.cause.unlock", unlock_path=path)
        for neg_class, info in sorted(meta.negatives.items()):
            if info.get("hint") == "delay":
                self._emit(
                    "lqr.cause.negative",
                    negative_control=neg_class,
                    blocking_outcome=cov.BLOCK_UNLOCK_AFTER_DELAY,
                )
            elif self.cycle > info.get("cycle", self.cycle):
                self._emit(
                    "lqr.cause.negative",
                    negative_control=neg_class,
                    blocking_outcome=cov.BLOCK_STAYS_THEN_LEGAL,
                )
        meta.negatives = {}
        if (
            meta.cause == CAUSE_TM
            and meta.req is not None
            and meta.req.special_mode_request == 0
        ):
            self._emit(
                "lqr.special.control",
                special_control=cov.SPECIAL_CTRL_REQ_NORMAL_CTM_HINT_UNLOCKED,
            )

    def _tlb_hint_hit(self, inputs: Any, tlb_id: int) -> bool:
        if not inputs:
            return False
        if not inputs.get("io_tlb_hint_resp_valid", 0):
            return False
        if inputs.get("io_tlb_hint_resp_bits_replay_all", 0):
            return True
        return int(inputs.get("io_tlb_hint_resp_bits_id", 0)) == int(tlb_id)

    def _fast_tlb_hit(self, sample: Any, tlb_id: int) -> bool:
        return bool(
            sample.input("io_fast_tlb_hint_valid")
            and int(sample.input("io_fast_tlb_hint_bits_id")) == int(tlb_id)
        )

    def _load_wake_hit(self, inputs: Any, mshr: int) -> bool:
        if not inputs:
            return False
        for ch in range(2):
            if inputs.get(f"io_loadWakeup_{ch}_valid", 0) and int(
                inputs.get(f"io_loadWakeup_{ch}_bits_mshrId", 0)
            ) == int(mshr):
                return True
        return False

    def _store_addr_wake_hit(self, inputs: Any, block_sq: Any) -> bool:
        if not inputs:
            return False
        for ch in range(2):
            if not inputs.get(f"io_storeAddrWakeup_{ch}_valid", 0):
                continue
            sq = _sq_hist_pin(
                inputs, f"io_storeAddrWakeup_{ch}_bits_sqIdx"
            )
            if _sq_total(sq) == _sq_total(block_sq):
                return True
        return False

    def _store_data_wake_hit(self, inputs: Any, block_sq: Any) -> bool:
        if not inputs:
            return False
        for ch in range(2):
            if not inputs.get(f"io_storeDataWakeup_{ch}_valid", 0):
                continue
            sq = _sq_hist_pin(inputs, f"io_storeDataWakeup_{ch}_bits_sqIdx")
            if _sq_total(sq) == _sq_total(block_sq):
                return True
        return False

    def _store_data_write_hit(self, sample: Any, block_sq: Any) -> bool:
        for ch in range(2):
            if not sample.input(f"io_storeDataWrite_{ch}_valid"):
                continue
            sq = _sq_pin(sample, f"io_storeDataWrite_{ch}_bits")
            if _sq_total(sq) == _sq_total(block_sq):
                return True
        return False

    def _l2_hint_match(self, sample: Any, mshr: int) -> bool | None:
        for ch in range(2):
            if not sample.input(f"io_l2_hint_{ch}_valid"):
                continue
            if int(sample.input(f"io_l2_hint_{ch}_bits_sourceId")) != int(
                mshr
            ):
                continue
            return bool(sample.input(f"io_l2_hint_{ch}_bits_isKeyword"))
        return None

    def _l2_hint_any_hist(self, mshr: int) -> bool:
        for back in range(1, min(len(self.hist), 8) + 1):
            inputs = self.hist[-back]
            for ch in range(2):
                if inputs.get(f"io_l2_hint_{ch}_valid", 0) and int(
                    inputs.get(f"io_l2_hint_{ch}_bits_sourceId", 0)
                ) == int(mshr):
                    return True
        return False

    def _mmio_hit(self, inputs: Any, lq: Any) -> bool:
        if not inputs or not inputs.get("io_mmioWakeup_valid", 0):
            return False
        if int(inputs.get("io_mmioWakeup_bits_flag", 0)) != int(lq.flag):
            return False
        return int(inputs.get("io_mmioWakeup_bits_value", 0)) == int(lq.value)

    def _nc_hit(self, inputs: Any, lq: Any) -> bool:
        if not inputs or not inputs.get("io_ncWakeup_valid", 0):
            return False
        if int(inputs.get("io_ncWakeup_bits_flag", 0)) != int(lq.flag):
            return False
        return int(inputs.get("io_ncWakeup_bits_value", 0)) == int(lq.value)

    def _mark_negative(
        self,
        meta: SlotMeta,
        neg_class: int,
        *,
        sample: Any,
        hint: str = "stay",
        idle_cls: int | None = None,
    ) -> None:
        meta.negatives.setdefault(
            neg_class, {"cycle": self.cycle, "hint": hint}
        )
        if idle_cls is not None:
            meta.idle_classes.add(idle_cls)
            self._open_negative_window(sample, meta.slot, idle_cls)

    def _init_blocking_on_enq(
        self, sample: Any, meta: SlotMeta, req: Any, ev: Any
    ) -> None:
        cause = req.rep_info.cause
        prev1 = self._prev_inputs(1) or {}
        prev2 = self._prev_inputs(2) or {}
        prev3 = self._prev_inputs(3) or {}
        paths: set[int] = set()
        block = True
        if cause in DIRECT_CAUSES:
            block = False
            paths.add(cov.UNLOCK_DIRECT_ENQ)
        elif cause == CAUSE_TM:
            tlb_id = req.rep_info.tlb_id
            unalign = req.rep_info.rep_from_unalign_head
            hint_now = self._tlb_hint_hit(prev1, tlb_id)
            hint_prev = self._tlb_hint_hit(prev2, tlb_id)
            fast = self._fast_tlb_hit(sample, tlb_id)
            full = bool(req.rep_info.tlb_full)
            block = (
                not full
                and not hint_now
                and not (unalign and hint_prev)
                and not fast
            )
            if full:
                paths.add(cov.UNLOCK_TM_FULL)
            if hint_now:
                paths.add(cov.UNLOCK_TM_SLOW_HINT)
            if unalign and hint_prev:
                paths.add(cov.UNLOCK_TM_UNALIGN_HISTORY)
            if fast:
                paths.add(cov.UNLOCK_TM_FAST_HINT)
            if req.special_mode_request:
                block = False
                paths.add(cov.UNLOCK_TM_SPECIAL_REQUEST)
                self._emit(
                    "lqr.special.control",
                    special_control=cov.SPECIAL_CTRL_REQ_CTM_UNBLOCKED,
                )
            meta.tlb_id = tlb_id
            if block:
                if not unalign and hint_prev:
                    self._mark_negative(
                        meta,
                        cov.NEG_STALE_HISTORY,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_STALE_HISTORY_HINT,
                    )
                elif any(
                    self._tlb_hint_hit(self.hist[-b], tlb_id)
                    for b in range(3, min(len(self.hist), 8) + 1)
                ):
                    self._mark_negative(
                        meta,
                        cov.NEG_STALE_HISTORY,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_STALE_HISTORY_HINT,
                    )
        elif cause == CAUSE_DM:
            handled = bool(req.handled_by_mshr)
            mshr = int(req.rep_info.mshr_id)
            unalign = bool(req.rep_info.rep_from_unalign_head)
            meta.miss_mshr = mshr if handled else 0
            meta.data_last_beat = int(req.rep_info.last_beat)
            if handled:
                hit_now = self._load_wake_hit(prev1, mshr)
                hit_prev = self._load_wake_hit(prev2, mshr)
                hit_pp = self._load_wake_hit(prev3, mshr)
                block = (
                    not hit_now
                    and not hit_prev
                    and not (unalign and hit_pp)
                )
                if hit_now or hit_prev:
                    paths.add(cov.UNLOCK_DM_LOAD_WAKEUP)
                if unalign and hit_pp:
                    paths.add(cov.UNLOCK_DM_UNALIGN_HISTORY)
                if block:
                    expired = False
                    if not unalign and hit_pp:
                        expired = True
                    for b in range(4, min(len(self.hist), 8) + 1):
                        if self._load_wake_hit(self.hist[-b], mshr):
                            expired = True
                    if self._l2_hint_any_hist(mshr):
                        expired = True
                    if expired:
                        self._mark_negative(
                            meta,
                            cov.NEG_STALE_HISTORY,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_STALE_HISTORY_HINT,
                        )
            else:
                block = True
        elif cause == CAUSE_FF:
            wait = req.rep_info.data_inv_sq_idx
            meta.block_sq = wait
            wake_match = self._store_data_wake_hit(prev1, wait)
            write_match = self._store_data_write_hit(sample, wait)
            if write_match:
                block = False
                paths.add(cov.UNLOCK_FF_WRITE_FAST)
            if wake_match:
                block = False
                paths.add(cov.UNLOCK_FF_ENQ_FAST)
        elif cause == CAUSE_MA:
            meta.block_sq = req.rep_info.addr_inv_sq_idx
            meta.strict = int(req.uop.load_wait_strict)
        elif cause in (CAUSE_RAW, CAUSE_SMF):
            meta.block_sq = req.uop.sq_idx
        elif cause == CAUSE_UNCACHE:
            lq = req.lq_idx
            expired = False
            for b in range(2, min(len(self.hist), 8) + 1):
                inputs = self.hist[-b]
                if self._mmio_hit(inputs, lq) or self._nc_hit(inputs, lq):
                    expired = True
            if expired:
                self._mark_negative(
                    meta,
                    cov.NEG_STALE_HISTORY,
                    sample=sample,
                    idle_cls=cov.NEG_INPUT_STALE_HISTORY_HINT,
                )
        meta.blocking = block
        if not block:
            meta.unlocked_cycle = sample.cycle
            self._emit_unlocks(meta, paths)

    def _update_slot_cycle(self, sample: Any, meta: SlotMeta) -> None:
        if meta.pending or meta.req is None or not meta.blocking:
            return
        if meta.slot in self._just_enqueued:
            meta.pending = False
            return
        cause = meta.cause
        prev1 = self._prev_inputs(1) or {}
        paths: set[int] = set()
        unblock = False
        if cause == CAUSE_MA and meta.block_sq is not None:
            block_sq = meta.block_sq
            deq = _sq_pin(sample, "io_sqDeqPtr")
            if sample.input("io_sqEmpty"):
                unblock = True
                paths.add(cov.UNLOCK_SQ_EMPTY)
            ready_ptr = _sq_pin(sample, "io_stAddrReadySqPtr")
            upper = _sq_pin(sample, "io_physicalUpperSqIdx")
            if _sq_is_after(ready_ptr, block_sq):
                unblock = True
                paths.add(cov.UNLOCK_MA_PTR)
            vec_bit = bool(
                sample.input(f"io_stAddrReadyVec_{block_sq.value}")
            )
            if (
                not meta.strict
                and vec_bit
                and _sq_is_after(upper, block_sq)
            ):
                unblock = True
                paths.add(cov.UNLOCK_MA_VEC)
            if self._store_addr_wake_hit(prev1, block_sq) and _sq_in_physical(
                block_sq, deq
            ):
                unblock = True
                paths.add(cov.UNLOCK_MA_WAKEUP)
        elif cause == CAUSE_FF and meta.block_sq is not None:
            block_sq = meta.block_sq
            if sample.input("io_sqEmpty"):
                unblock = True
                paths.add(cov.UNLOCK_SQ_EMPTY)
            ready_ptr = _sq_pin(sample, "io_stDataReadySqPtr")
            if _sq_is_after(ready_ptr, block_sq):
                unblock = True
                paths.add(cov.UNLOCK_FF_PTR)
            if sample.input(f"io_stDataReadyVec_{block_sq.value}"):
                unblock = True
                paths.add(cov.UNLOCK_FF_VEC)
            if self._store_data_wake_hit(prev1, block_sq):
                unblock = True
                paths.add(cov.UNLOCK_FF_WAKEUP)
        elif cause == CAUSE_TM:
            if self._tlb_hint_hit(prev1, meta.tlb_id):
                unblock = True
                paths.add(cov.UNLOCK_TM_SLOW_HINT)
            if self._fast_tlb_hit(sample, meta.tlb_id):
                unblock = True
                paths.add(cov.UNLOCK_TM_FAST_HINT)
        elif cause == CAUSE_DM:
            if meta.pending_l2_delayed:
                unblock = True
                paths.add(cov.UNLOCK_DM_L2_OTHER_DELAYED)
                meta.pending_l2_delayed = False
            mshr = meta.miss_mshr
            if self._load_wake_hit(prev1, mshr):
                unblock = True
                paths.add(cov.UNLOCK_DM_LOAD_WAKEUP)
            l2_kw = self._l2_hint_match(sample, mshr)
            if l2_kw is not None:
                this_beat = bool(
                    (l2_kw and meta.data_last_beat)
                    or ((not l2_kw) and (not meta.data_last_beat))
                )
                if this_beat:
                    unblock = True
                    paths.add(cov.UNLOCK_DM_L2_CURRENT)
                else:
                    meta.pending_l2_delayed = True
        elif cause == CAUSE_RAR:
            lq = meta.req.lq_idx
            ld = _lq_pin(sample, "io_ldWbPtr")
            if (not sample.input("io_rarFull")) or (not _lq_is_after(lq, ld)):
                unblock = True
                paths.add(cov.UNLOCK_RAR_FULL_RELEASE)
        elif cause == CAUSE_RAW and meta.block_sq is not None:
            ptr = _sq_pin(sample, "io_stAddrReadySqPtr")
            if (not sample.input("io_rawFull")) or _sq_not_after(
                meta.block_sq, ptr
            ):
                unblock = True
                paths.add(cov.UNLOCK_RAW_FULL_RELEASE)
        elif cause == CAUSE_SMF and meta.block_sq is not None:
            deq = _sq_pin(sample, "io_sqDeqPtr")
            if _sq_not_after(meta.block_sq, deq):
                unblock = True
                paths.add(cov.UNLOCK_SMF_SQ_DEQ)
        elif cause == CAUSE_UNCACHE:
            lq = meta.req.lq_idx
            if self._mmio_hit(prev1, lq):
                unblock = True
                paths.add(cov.UNLOCK_UNCACHE_MMIO)
            if self._nc_hit(prev1, lq):
                unblock = True
                paths.add(cov.UNLOCK_UNCACHE_NC)
        if unblock:
            meta.blocking = False
            meta.unlocked_cycle = sample.cycle
            self._emit_unlocks(meta, paths)


    # -- negative stimulus observation ------------------------------------

    def _detect_negative_for_slot(self, sample: Any, meta: SlotMeta) -> None:
        if meta.pending or meta.req is None or not meta.blocking:
            return
        cause = meta.cause
        req = meta.req
        if cause == CAUSE_MA and meta.block_sq is not None:
            sq = meta.block_sq
            deq = _sq_pin(sample, "io_sqDeqPtr")
            for ch in range(2):
                valid = sample.input(f"io_storeAddrWakeup_{ch}_valid")
                wsq = _sq_pin(sample, f"io_storeAddrWakeup_{ch}_bits_sqIdx")
                if valid:
                    if _sq_total(wsq) == _sq_total(sq):
                        if not _sq_in_physical(sq, deq):
                            self._mark_negative(
                                meta,
                                cov.NEG_OUTSIDE_PHYSICAL_WINDOW,
                                sample=sample,
                            )
                    else:
                        if (wsq.first_flag, wsq.second_flag) != (
                            sq.first_flag,
                            sq.second_flag,
                        ):
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_FLAG,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_FLAG_POINTER,
                            )
                        else:
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_VALUE,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_VALUE_POINTER,
                            )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                else:
                    if _sq_total(wsq) == _sq_total(sq):
                        self._mark_negative(
                            meta,
                            cov.NEG_INVALID_LANE,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_INVALID_LANE_WAKEUP,
                        )
            if sq.value < 64:
                vec = bool(sample.input(f"io_stAddrReadyVec_{sq.value}"))
                upper = _sq_pin(sample, "io_physicalUpperSqIdx")
                if meta.strict and vec and _sq_is_after(upper, sq):
                    self._mark_negative(
                        meta, cov.NEG_STRICT_BLOCKS_VEC, sample=sample
                    )
                if (not meta.strict) and vec and not _sq_is_after(upper, sq):
                    self._mark_negative(
                        meta, cov.NEG_UPPER_EXCLUDES_VEC, sample=sample
                    )
        elif cause == CAUSE_FF and meta.block_sq is not None:
            sq = meta.block_sq
            for ch in range(2):
                valid = sample.input(f"io_storeDataWrite_{ch}_valid")
                wsq = _sq_pin(sample, f"io_storeDataWrite_{ch}_bits")
                if valid:
                    if _sq_total(wsq) != _sq_total(sq):
                        if (wsq.first_flag, wsq.second_flag) != (
                            sq.first_flag,
                            sq.second_flag,
                        ):
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_FLAG,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_FLAG_POINTER,
                            )
                        else:
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_VALUE,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_VALUE_POINTER,
                            )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                else:
                    if _sq_total(wsq) == _sq_total(sq):
                        self._mark_negative(
                            meta,
                            cov.NEG_DISABLED_PAYLOAD,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_DISABLED_PAYLOAD,
                        )
                valid = sample.input(f"io_storeDataWakeup_{ch}_valid")
                wsq = _sq_pin(
                    sample, f"io_storeDataWakeup_{ch}_bits_sqIdx"
                )
                if valid:
                    if _sq_total(wsq) != _sq_total(sq):
                        if (wsq.first_flag, wsq.second_flag) != (
                            sq.first_flag,
                            sq.second_flag,
                        ):
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_FLAG,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_FLAG_POINTER,
                            )
                        else:
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_SQ_VALUE,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_VALUE_POINTER,
                            )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                else:
                    if _sq_total(wsq) == _sq_total(sq):
                        self._mark_negative(
                            meta,
                            cov.NEG_INVALID_LANE,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_INVALID_LANE_WAKEUP,
                        )
        elif cause == CAUSE_TM:
            if sample.input("io_tlb_hint_resp_valid"):
                tid = int(sample.input("io_tlb_hint_resp_bits_id"))
                all_flag = sample.input("io_tlb_hint_resp_bits_replay_all")
                if not all_flag and tid != meta.tlb_id:
                    self._mark_negative(
                        meta,
                        cov.NEG_WRONG_TLB_ID,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                    )
                    self._mark_negative(
                        meta,
                        cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                    )
            if sample.input("io_fast_tlb_hint_valid"):
                fid = int(sample.input("io_fast_tlb_hint_bits_id"))
                if fid != meta.tlb_id:
                    self._mark_negative(
                        meta,
                        cov.NEG_WRONG_TLB_ID,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                    )
                    self._mark_negative(
                        meta,
                        cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                        sample=sample,
                        idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                    )
        elif cause == CAUSE_DM:
            handled = bool(req.handled_by_mshr)
            req_mshr = int(req.rep_info.mshr_id)
            for ch in range(2):
                lv = sample.input(f"io_loadWakeup_{ch}_valid")
                lms = int(sample.input(f"io_loadWakeup_{ch}_bits_mshrId"))
                if lv:
                    if handled:
                        if lms != meta.miss_mshr:
                            self._mark_negative(
                                meta,
                                cov.NEG_WRONG_MSHR_ID,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                            )
                            self._mark_negative(
                                meta,
                                cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                                sample=sample,
                                idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                            )
                    else:
                        if lms == req_mshr:
                            self._mark_negative(
                                meta,
                                cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                                sample=sample,
                                hint="nonmshr",
                                idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                            )
                hvalid = sample.input(f"io_l2_hint_{ch}_valid")
                if not hvalid:
                    continue
                sid = int(sample.input(f"io_l2_hint_{ch}_bits_sourceId"))
                kw = bool(
                    sample.input(f"io_l2_hint_{ch}_bits_isKeyword")
                )
                if handled:
                    if sid != meta.miss_mshr:
                        self._mark_negative(
                            meta,
                            cov.NEG_WRONG_MSHR_ID,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                    else:
                        this_beat = bool(
                            (kw and meta.data_last_beat)
                            or ((not kw) and (not meta.data_last_beat))
                        )
                        if not this_beat:
                            if meta.data_last_beat == 0 and kw:
                                cls = cov.NEG_WRONG_L2_BEAT
                            else:
                                cls = cov.NEG_WRONG_L2_KEYWORD
                            self._mark_negative(
                                meta, cls, sample=sample, hint="delay"
                            )
                else:
                    if sid == req_mshr:
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            hint="nonmshr",
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
        elif cause == CAUSE_UNCACHE:
            lq = req.lq_idx
            for kind in ("io_mmioWakeup", "io_ncWakeup"):
                valid = sample.input(f"{kind}_valid")
                flag = int(sample.input(f"{kind}_bits_flag"))
                value = int(sample.input(f"{kind}_bits_value"))
                if valid:
                    if flag != int(lq.flag):
                        self._mark_negative(
                            meta,
                            cov.NEG_WRONG_SQ_FLAG,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_FLAG_POINTER,
                        )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                    elif value != int(lq.value):
                        self._mark_negative(
                            meta,
                            cov.NEG_WRONG_SQ_VALUE,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_VALUE_POINTER,
                        )
                        self._mark_negative(
                            meta,
                            cov.NEG_NONMATCHING_KEEPS_BLOCKED,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_WRONG_ID_HINT,
                        )
                else:
                    if flag == int(lq.flag) and value == int(lq.value):
                        self._mark_negative(
                            meta,
                            cov.NEG_DISABLED_PAYLOAD,
                            sample=sample,
                            idle_cls=cov.NEG_INPUT_DISABLED_PAYLOAD,
                        )

    # -- specialMode model and control -----------------------------------

    def _observe_special_mode(self, sample: Any, cur_redirect: Any) -> None:
        pin = 1 if sample.output("io_specialMode") else 0
        prev_pin = self.prev_special_pin
        head = (
            sample.input("io_robHeadPtr_flag"),
            sample.input("io_robHeadPtr_value"),
            sample.input("io_robHeadPtr_isFormer"),
        )
        prev_inputs = self._prev_inputs(1)
        if prev_inputs is None:
            prev_head = None
        else:
            prev_head = (
                prev_inputs.get("io_robHeadPtr_flag", 0),
                prev_inputs.get("io_robHeadPtr_value", 0),
                prev_inputs.get("io_robHeadPtr_isFormer", 0),
            )
        moved = prev_head is None or head != prev_head
        is_load = bool(sample.input("io_robHeadIsLoad"))
        flush = LqrTransactionLedger._rob_need_flush(
            head[0], head[1], head[2], cur_redirect
        )
        # emit premature events after one confirming quiet cycle
        still_premature = []
        for ev in self.premature_events:
            if self.cycle > ev["cycle"]:
                if pin == 0:
                    mapping = {
                        "head_move": cov.SPECIAL_PREMATURE_HEAD_MOVE,
                        "not_load": cov.SPECIAL_PREMATURE_NOT_LOAD,
                        "redirect": cov.SPECIAL_PREMATURE_REDIRECT,
                        "former_latter": cov.SPECIAL_PREMATURE_HEAD_MOVE,
                    }
                    if ev["kind"] in mapping:
                        self._emit(
                            "lqr.special.mode",
                            special_event=mapping[ev["kind"]],
                        )
                    continue
            still_premature.append(ev)
        self.premature_events = still_premature
        if prev_pin == 1 and pin == 0:
            info = self.special_exit_info or {}
            cause = self.special_exit_cause
            if cause == "head_move":
                old_head = info.get("old_head")
                new_head = info.get("new_head")
                wrapped = False
                if old_head is not None and new_head is not None:
                    if (old_head[1] == 0xFF and new_head[1] == 0x00) or (
                        old_head[0] != new_head[0]
                        and new_head[1] <= old_head[1]
                        and old_head[1] >= 0xC0
                    ):
                        wrapped = True
                if wrapped:
                    self._emit(
                        "lqr.special.mode",
                        special_event=cov.SPECIAL_ROB_HEAD_WRAP_EXIT,
                    )
                elif (
                    old_head is not None
                    and new_head is not None
                    and old_head[0] == new_head[0]
                    and old_head[1] == new_head[1]
                    and old_head[2] != new_head[2]
                ):
                    self._emit(
                        "lqr.special.mode",
                        special_event=cov.SPECIAL_FORMER_LATTER_EXIT,
                    )
                else:
                    self._emit(
                        "lqr.special.mode",
                        special_event=cov.SPECIAL_EXIT_HEAD_MOVED,
                    )
            elif cause == "not_load":
                self._emit(
                    "lqr.special.mode",
                    special_event=cov.SPECIAL_EXIT_NOT_LOAD,
                )
            elif cause == "redirect":
                self._emit(
                    "lqr.special.mode",
                    special_event=cov.SPECIAL_EXIT_REDIRECT,
                )
            elif cause == "former_latter":
                self._emit(
                    "lqr.special.mode",
                    special_event=cov.SPECIAL_FORMER_LATTER_EXIT,
                )
            self.special_exit_cause = None
            self.special_exit_info = None
            self.special_last_ldwb_fire = None
            self.special_saw_refeed = False
        elif prev_pin == 0 and pin == 1:
            self._emit(
                "lqr.special.mode",
                special_event=cov.SPECIAL_ENTRY_2048,
            )
            if self.special_saw_refeed:
                self._emit(
                    "lqr.special.mode",
                    special_event=cov.SPECIAL_REFEEDBACK_KEEPS_COUNTER,
                )
        exit_cond = moved or (not is_load) or flush
        if exit_cond:
            kind = "head_move" if moved else (
                "not_load" if not is_load else "redirect"
            )
            if prev_pin == 0 and self.special_counter > 0:
                self.premature_events.append(
                    {"kind": kind, "cycle": self.cycle}
                )
            self.special_exit_cause = kind
            self.special_exit_info = {
                "old_head": prev_head,
                "new_head": head,
            }
            self.special_counter = 0
            self.special_mode_reg = False
        else:
            if not self.special_mode_reg:
                if self.special_counter == 2047:
                    self.special_mode_reg = True
                else:
                    self.special_counter += 1
            if self.special_counter == 2047 and pin == 0:
                self._emit(
                    "lqr.special.mode",
                    special_event=cov.SPECIAL_BELOW_2047,
                )
        self.prev_special_pin = pin

    def _sample_special_control_fire(
        self, sample: Any, meta: SlotMeta, lane: int
    ) -> None:
        pin = 1 if sample.output("io_specialMode") else 0
        ld = _lq_pin(sample, "io_ldWbPtr")
        lq = meta.req.lq_idx if meta.req is not None else None
        match = bool(
            lq is not None
            and int(lq.flag) == int(ld.flag)
            and int(lq.value) == int(ld.value)
        )
        if pin:
            if match:
                self._emit(
                    "lqr.special.control",
                    special_control=cov.SPECIAL_CTRL_LIMIT_LDWB_SELECTED,
                )
                if (
                    meta.cause == CAUSE_TM
                    and meta.req is not None
                    and meta.req.special_mode_request == 1
                ):
                    self._emit(
                        "lqr.special.control",
                        special_control=cov.SPECIAL_CTRL_REQ_LDWB_SELECTED,
                    )
                key = (int(lq.flag), int(lq.value))
                if (
                    self.special_last_ldwb_fire is not None
                    and key != self.special_last_ldwb_fire
                ):
                    self._emit(
                        "lqr.special.control",
                        special_control=cov.SPECIAL_CTRL_LIMIT_LDWB_PROGRESSED,
                    )
                self.special_last_ldwb_fire = key
        else:
            if meta.special_blocked:
                self._emit(
                    "lqr.special.control",
                    special_control=cov.SPECIAL_CTRL_LIMIT_NORMAL_AFTER_EXIT,
                )
                meta.special_blocked = False
            self.special_last_ldwb_fire = None


    # -- idle window and negative isolation ------------------------------

    def _open_negative_window(
        self, sample: Any, slot: int | None, idle_cls: int
    ) -> None:
        self.negative_window_classes.add(idle_cls)
        if not self.negative_window_active:
            self.negative_window_active = True
            self.negative_window_start_cycle = self.cycle
            self.negative_window_occupancy = (
                int(sample.output("io_lqFull")),
                int(sample.output("io_replayAllocate")),
            )
            self.negative_window_occupancy_same = True
            self.negative_window_no_valid = True
            self.negative_window_ready_seen = any(
                sample.input(f"io_replay_{i}_ready") for i in range(3)
            )
            self.negative_window_slot = slot

    def _close_idle_window_on_fire(self, sample: Any, meta: SlotMeta) -> None:
        meta_classes = set(meta.idle_classes)
        window_classes = set(self.negative_window_classes)
        all_classes = meta_classes | window_classes
        if meta_classes or window_classes:
            if self.negative_window_active or meta_classes:
                self._emit(
                    "lqr.idle.window",
                    idle_window_class=cov.IDLE_NEGATIVE_WINDOW,
                    idle_replay_valid=cov.IDLE_VALID_NEGATIVE_ZERO,
                )
            classes_sorted = sorted(all_classes)
            for cls in classes_sorted:
                self._emit(
                    "lqr.idle.negative",
                    negative_input_class=cls,
                    isolation_outcome=cov.ISOLATION_LEGAL_UNLOCK_COMPLETES,
                )
            if classes_sorted:
                base_cls = classes_sorted[0]
                self._emit(
                    "lqr.idle.negative",
                    negative_input_class=base_cls,
                    isolation_outcome=cov.ISOLATION_TARGET_BLOCKED,
                )
                if self.negative_window_no_valid:
                    self._emit(
                        "lqr.idle.negative",
                        negative_input_class=base_cls,
                        isolation_outcome=cov.ISOLATION_NO_FAKE_VALID,
                    )
                if self.negative_window_occupancy_same:
                    self._emit(
                        "lqr.idle.negative",
                        negative_input_class=base_cls,
                        isolation_outcome=cov.ISOLATION_OCCUPANCY_UNCHANGED,
                    )
                if self.released_slot_quiet_seen or (
                    cov.NEG_INPUT_STALE_FEEDBACK_RELEASED in all_classes
                ):
                    self._emit(
                        "lqr.idle.negative",
                        negative_input_class=base_cls,
                        isolation_outcome=cov.ISOLATION_RELEASED_SLOT_QUIET,
                    )
            self._emit(
                "lqr.idle.window",
                idle_window_class=cov.IDLE_POSITIVE_PAIR,
                idle_replay_valid=cov.IDLE_VALID_POSITIVE_NONZERO,
            )
            self.negative_window_active = False
            self.negative_window_classes = set()
            self.negative_window_occupancy = None
            self.negative_window_slot = None
            self.negative_window_no_valid = True
            self.negative_window_occupancy_same = True
            for other in self.meta.values():
                other.idle_classes = set()
            meta.idle_classes = set()
        elif self.empty_window_open:
            self._emit(
                "lqr.idle.window",
                idle_window_class=cov.IDLE_POSITIVE_PAIR,
                idle_replay_valid=cov.IDLE_VALID_POSITIVE_NONZERO,
            )
            self.empty_window_open = False
            meta.idle_classes = set()

    # -- cycle orchestration ---------------------------------------------

    def _observe_cycle(
        self,
        sample: Any,
        events: dict,
        cur_redirect: Any,
        pre_live: set,
        cancelled: list,
    ) -> None:
        if not events.get("fires"):
            self._sample_all_backpressured(sample)
        metas = list(self.meta.values())
        for meta in metas:
            if meta.live:
                self._update_slot_cycle(sample, meta)
        for meta in metas:
            if not meta.live:
                continue
            self._detect_negative_for_slot(sample, meta)
            if (
                meta.cause == CAUSE_TM
                and meta.req is not None
                and meta.req.special_mode_request == 0
                and meta.blocking
                and not meta.pending
            ):
                meta.ctm_blocked_cycles += 1
                if meta.ctm_blocked_cycles >= 2 and not meta.ctm_stays_emitted:
                    self._emit(
                        "lqr.special.control",
                        special_control=cov.SPECIAL_CTRL_REQ_NORMAL_CTM_BLOCKED,
                    )
                    meta.ctm_stays_emitted = True
        # valid=0 enqueue carrying payload for a live slot (isolation control)
        for lane in range(3):
            if sample.input(f"io_enq_{lane}_valid"):
                continue
            slot = int(sample.input(f"io_enq_{lane}_bits_schedIndex"))
            if slot not in self.live:
                continue
            need = sample.input(f"io_enq_{lane}_bits_rep_info_need_rep")
            cause_any = any(
                sample.input(f"io_enq_{lane}_bits_rep_info_cause_{i}")
                for i in range(13)
            )
            if need or cause_any:
                self.valid0_switch_seen = True
                self._open_negative_window(
                    sample, slot, cov.NEG_INPUT_VALID0_ENQ_SWITCH
                )
        self._observe_special_mode(sample, cur_redirect)
        # specialMode selection limit: schedulable non-LQ-head entries stay blocked
        pin = bool(sample.output("io_specialMode"))
        if pin:
            ld = _lq_pin(sample, "io_ldWbPtr")
            for meta in metas:
                if (
                    not meta.live
                    or meta.req is None
                    or meta.need_rep != 1
                    or meta.pending
                    or meta.blocking
                    or meta.fired_since_enq
                ):
                    continue
                lq = meta.req.lq_idx
                if int(lq.flag) == int(ld.flag) and int(lq.value) == int(
                    ld.value
                ):
                    continue
                lane = meta.slot % 3
                if (
                    sample.output(f"io_replay_{lane}_valid")
                    and sample.output(f"io_replay_{lane}_bits_replayQueueIdx")
                    == meta.slot
                ):
                    continue
                if not meta.special_blocked:
                    meta.special_nonldwb_seen += 1
                    if meta.special_nonldwb_seen >= 2:
                        self._emit(
                            "lqr.special.control",
                            special_control=cov.SPECIAL_CTRL_LIMIT_NON_LDWB_BLOCKED,
                        )
                        meta.special_blocked = True
        # cancelled old identities stay absent over a bounded window
        still_pending = []
        for item in self.pending_absent:
            slot = item["slot"]
            uid = item["uid"]
            old_live = bool(
                slot in self.live
                and self.meta.get(slot) is not None
                and self.meta[slot].live
                and self.meta[slot].uid == uid
            )
            fired_old = False
            for response in self.ledger.responses[-6:]:
                if response.replay_queue_idx == slot and response.uid == uid:
                    fired_old = True
            if old_live or fired_old:
                item["quiet"] = False
            else:
                item["cycles"] += 1
                if item["quiet"] and item["cycles"] >= 2:
                    self._emit(
                        "lqr.redirect.cancel",
                        redirect_state=item["state"],
                        cancel_outcome=cov.CANCEL_OLD_UID_ABSENT,
                    )
                    continue
            still_pending.append(item)
        self.pending_absent = still_pending

    def _finish_cycle(self, sample: Any, cur_redirect: Any) -> None:
        if self.negative_window_active:
            occ = (
                int(sample.output("io_lqFull")),
                int(sample.output("io_replayAllocate")),
            )
            if self.negative_window_occupancy is None:
                self.negative_window_occupancy = occ
            elif occ != self.negative_window_occupancy:
                self.negative_window_occupancy_same = False
            if any(
                sample.output(f"io_replay_{i}_valid") for i in range(3)
            ):
                self.negative_window_no_valid = False
            if any(sample.input(f"io_replay_{i}_ready") for i in range(3)):
                self.negative_window_ready_seen = True
        if (
            not self.live
            and not self._events.get("alloc")
            and not self._events.get("enq")
            and not self.negative_window_active
        ):
            self.empty_cycles += 1
        else:
            self.empty_cycles = 0
        if (
            self.empty_cycles >= 3
            and not self.empty_window_open
            and not self.negative_window_active
        ):
            if all(
                not sample.output(f"io_replay_{i}_valid") for i in range(3)
            ) and not sample.output("io_replayAllocate"):
                self._emit(
                    "lqr.idle.window",
                    idle_window_class=cov.IDLE_EMPTY_WINDOW,
                    idle_replay_valid=cov.IDLE_VALID_NEGATIVE_ZERO,
                )
                self.empty_window_open = True
        self.hist.append(dict(sample.inputs))
        if len(self.hist) > 8:
            self.hist.pop(0)
        self.prev = sample
        self.last_redirect = cur_redirect
