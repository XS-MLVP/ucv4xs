"""Real-snapshot functional coverage observer for LoadQueueRAR.

This module connects the 12 formal coverage groups in `coverage.py` to the
single transaction consumption path of `LoadQueueRAREnv`: each cycle the
immutable same-edge monitor snapshot is compared against the independent
`LoadQueueRARModel` by the checker, and only after that comparison succeeds
does the observer classify the real observed port values into outcome-class
bins.  Bins are never inferred from expected values: every condition below
reads an actual exported DUT output from the snapshot (ready / resp_valid /
resp_bits_nuke / lqFull / perf_0_value / perf_1_value) and the independent
model only supplies the classification predicates (hash, ring age, record
identity ledger) that cannot be observed directly (OBS-2).
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional

from coverage import CoverageSampler
from model import (
    cacheline,
    deq_not_block,
    is_after_lq,
    partial_paddr_hash,
    rob_is_after_slot,
    rob_need_flush,
)
from transactions import LANE_COUNT


@dataclass(frozen=True)
class PreState:
    """Immutable copy of the independent model state before one sampled edge."""

    allocated: tuple
    released: tuple
    hashes: tuple
    uop_rob: tuple
    uop_lq: tuple
    prev_accepted: tuple
    prev_alloc_index: tuple
    prevprev_accepted: tuple
    prevprev_alloc_index: tuple
    release_mark_reg: tuple
    free_count: int
    release2_valid: int
    release2_paddr: int

    @property
    def allocated_count(self) -> int:
        return sum(1 for flag in self.allocated if flag)

    @classmethod
    def capture(cls, model: Any) -> "PreState":
        return cls(
            allocated=tuple(bool(x) for x in model.allocated),
            released=tuple(bool(x) for x in model.released),
            hashes=tuple(int(x) for x in model.hash),
            uop_rob=tuple(model.uop_rob),
            uop_lq=tuple(model.uop_lq),
            prev_accepted=tuple(int(x) for x in model.prev_accepted),
            prev_alloc_index=tuple(int(x) for x in model.prev_alloc_index),
            prevprev_accepted=tuple(int(x) for x in model.prevprev_accepted),
            prevprev_alloc_index=tuple(int(x) for x in model.prevprev_alloc_index),
            release_mark_reg=tuple(bool(x) for x in model.release_mark_reg),
            free_count=int(model.free_count),
            release2_valid=int(model.release2_valid),
            release2_paddr=int(model.release2_paddr),
        )


@dataclass(frozen=True)
class SlotMeta:
    """Independent per-slot provenance recorded when a record is accepted."""

    paddr: int
    rob: Any
    lq: Any
    hash: int
    nc: int
    data_valid: int
    generation: int
    alloc_cycle: int
    release_distance: Optional[int]
    release_hit_full_line: bool
    same_hash_diff_line_release: bool
    overwrote_released: bool


class FunctionalCoverageObserver:
    """Samples the formal coverage groups from real snapshot outcomes."""

    def __init__(self, sampler: CoverageSampler) -> None:
        self.sampler = sampler
        self._slot_meta: dict[int, SlotMeta] = {}
        self._generation: dict[int, int] = {}
        self._slot_last_released: dict[int, bool] = {}
        self._freed_hashes: set[int] = set()
        self._drained_wb_hashes: set[int] = set()
        self._revoked_hashes: set[int] = set()
        self._freed_by_revoke_slots: set[int] = set()
        self._nonaccepted_identities: list[tuple[int, int, Any]] = []
        self._positive_probe_contexts: set[tuple[int, Any]] = set()
        self._reset_cleared_contexts: set[tuple[int, Any]] = set()
        self._release_history: list[Optional[int]] = []
        self._pending: list[Optional[dict]] = [None, None, None]
        self._obs_history: list[dict] = []
        self._reset_seen = False
        self._cycles_since_reset = 0
        self._post_reset_idle_count = 0
        self._post_reset_query_submitted = False
        self._drained_wb_seen = False
        self._last_all_idle_cycle: Optional[int] = None
        self._prev_lq_full: Optional[int] = None
        self._prev_need_ready0 = False
        self._reused_slot_seen = False
        self._had_query_since_reset = False
        self._prev_reset = False

    # ------------------------------------------------------------------
    # Sampling helpers
    # ------------------------------------------------------------------

    def _sample(self, checkpoint: str, code: int) -> None:
        self.sampler.sample_checkpoint(checkpoint, code)

    def _if(self, checkpoint: str, code: int, condition: bool) -> None:
        if condition:
            self._sample(checkpoint, code)

    # ------------------------------------------------------------------
    # Independent query classification (predicates over pre-edge ledger)
    # ------------------------------------------------------------------

    @staticmethod
    def _record_context(
        pre: PreState, meta: dict[int, SlotMeta], query: Any
    ) -> dict:
        qhash = partial_paddr_hash(query.paddr)
        records = []
        for slot, allocated in enumerate(pre.allocated):
            if not allocated:
                continue
            rob = pre.uop_rob[slot]
            if rob is None:
                continue
            records.append(
                {
                    "slot": slot,
                    "hash": int(pre.hashes[slot]),
                    "released": bool(pre.released[slot]),
                    "rob": rob,
                    "lq": pre.uop_lq[slot],
                    "meta": meta.get(slot),
                }
            )
        same_hash = [r for r in records if r["hash"] == qhash]
        hash_released = [r for r in same_hash if r["released"]]
        released_younger = [
            r for r in hash_released if rob_is_after_slot(r["rob"], query.rob)
        ]
        same_hash_younger = [
            r for r in same_hash if rob_is_after_slot(r["rob"], query.rob)
        ]
        hash_younger_unreleased = [
            r for r in same_hash_younger if not r["released"]
        ]
        hash_released_not_younger = [
            r for r in hash_released if not rob_is_after_slot(r["rob"], query.rob)
        ]
        any_released = any(r["released"] for r in records)
        return {
            "qhash": qhash,
            "records": records,
            "same_hash": same_hash,
            "hash_released": hash_released,
            "released_younger": released_younger,
            "same_hash_younger": same_hash_younger,
            "hash_younger_unreleased": hash_younger_unreleased,
            "hash_released_not_younger": hash_released_not_younger,
            "any_released": any_released,
        }

    # ------------------------------------------------------------------
    # Main per-cycle observer entry
    # ------------------------------------------------------------------

    def observe(
        self,
        *,
        snapshot: Any,
        result: Any,
        pre: PreState,
        pipeline_known: bool,
    ) -> None:
        inputs = snapshot.inputs
        outs = snapshot.outputs
        cycle = int(snapshot.cycle)
        last_idle_before = self._last_all_idle_cycle
        qv = [query is not None for query in inputs.queries]
        need = [int(x) for x in result.need_enqueue]
        alloc_slots = list(result.alloc_slots)
        ready = [int(x) for x in outs.req_ready]
        resp_valid = [int(x) for x in outs.resp_valid]
        nuke = [int(x) for x in outs.resp_nuke]
        lq_full = int(outs.lq_full)
        perf0 = int(outs.perf0)
        perf1 = int(outs.perf1)
        pre_alloc_cnt = pre.allocated_count
        wb = inputs.ld_wb_ptr
        redirect = inputs.redirect
        release = inputs.release

        offsets: list[Optional[int]] = [None, None, None]
        need_count = 0
        for lane in range(LANE_COUNT):
            if need[lane]:
                offsets[lane] = need_count
                need_count += 1
        obs_accept = [
            bool(qv[l] and need[l] and ready[l] == 1) for l in range(LANE_COUNT)
        ]
        all_idle = (
            not any(qv)
            and not any(inputs.revoke_last)
            and not any(inputs.revoke_last_last)
            and redirect is None
            and release is None
            and inputs.reset == 0
        )

        # Freed-slot cause accounting from the independent pre-edge ledger.
        freed_causes: dict[int, set[str]] = {}
        for slot in result.freed_slots:
            causes: set[str] = set()
            entry_lq = pre.uop_lq[slot]
            entry_rob = pre.uop_rob[slot]
            if entry_lq is not None and deq_not_block(wb, entry_lq):
                causes.add("wb")
            if entry_rob is not None and rob_need_flush(entry_rob, redirect):
                causes.add("redirect")
            for lane in range(LANE_COUNT):
                if (
                    inputs.revoke_last[lane]
                    and pre.prev_accepted[lane]
                    and pre.prev_alloc_index[lane] == slot
                ):
                    causes.add("revoke_last")
                if (
                    inputs.revoke_last_last[lane]
                    and pre.prevprev_accepted[lane]
                    and pre.prevprev_alloc_index[lane] == slot
                ):
                    causes.add("revoke_last_last")
            freed_causes[slot] = causes

        release_history = self._release_history

        # ---------------- reset / warmup tracking ----------------
        if inputs.reset:
            self._if("C-RESET-POOL", 0, pre_alloc_cnt > 0)
            self._if(
                "C-RESET-POOL",
                1,
                lq_full == 0 and tuple(ready) == (1, 1, 1),
            )
            reset_idle = (
                not any(qv)
                and not any(inputs.revoke_last)
                and not any(inputs.revoke_last_last)
                and redirect is None
                and release is None
            )
            self._if(
                "C-RESET-WARMUP",
                0,
                reset_idle and lq_full == 0,
            )
            if not self._prev_reset:
                self._reset_cleared_contexts = set(self._positive_probe_contexts)
            self._positive_probe_contexts.clear()
            self._slot_meta.clear()
            self._generation.clear()
            self._slot_last_released.clear()
            self._freed_hashes.clear()
            self._drained_wb_hashes.clear()
            self._revoked_hashes.clear()
            self._freed_by_revoke_slots.clear()
            self._had_query_since_reset = False
            self._nonaccepted_identities.clear()
            self._pending = [None, None, None]
            self._post_reset_idle_count = 0
            self._post_reset_query_submitted = False
            self._cycles_since_reset = 0
            self._reset_seen = True
            self._drained_wb_seen = False
            self._reused_slot_seen = False
            self._prev_need_ready0 = False
        else:
            if self._reset_seen:
                self._cycles_since_reset += 1
            if all_idle:
                if (
                    self._post_reset_idle_count == 0
                    and lq_full == 0
                    and tuple(ready) == (1, 1, 1)
                ):
                    self._sample("C-RESET-WARMUP", 1)
                self._post_reset_idle_count += 1
                if (
                    self._post_reset_idle_count >= 2
                    and perf0 == 0
                    and perf1 == 0
                    and tuple(resp_valid) == (0, 0, 0)
                ):
                    self._sample("C-RESET-WARMUP", 4)
                self._if("C-IDLE-WARMUP", 0, perf0 == 0)
                self._if("C-IDLE-WARMUP", 1, perf1 == 0)
                self._if(
                    "C-IDLE-WARMUP", 2, tuple(resp_valid) == (0, 0, 0)
                )
            if not self._post_reset_query_submitted and any(qv):
                self._post_reset_query_submitted = True
                if any(ready[l] in (0, 1) for l in range(LANE_COUNT) if qv[l]):
                    self._sample("C-RESET-WARMUP", 2)

        # ---------------- idle hold ----------------
        if all_idle and not inputs.reset:
            self._last_all_idle_cycle = cycle
            self._if(
                "C-IDLE-HOLD", 4, tuple(resp_valid) == (0, 0, 0)
            )
            if tuple(resp_valid) == (0, 0, 0):
                if pre_alloc_cnt == 0 and lq_full == 0 and tuple(ready) == (1, 1, 1):
                    self._sample("C-IDLE-HOLD", 0)
                elif 0 < pre_alloc_cnt < 91 and lq_full == 0:
                    self._sample("C-IDLE-HOLD", 1)
                elif pre_alloc_cnt >= 91 and lq_full == 1:
                    self._sample("C-IDLE-HOLD", 2)

        # ---------------- allocation / ready outcome classes ----------------
        if not inputs.reset:
            for lane in range(LANE_COUNT):
                query = inputs.queries[lane]
                if query is None:
                    continue
                flushed = rob_need_flush(query.rob, redirect)
                if need[lane]:
                    if ready[lane] == 1 and obs_accept[lane]:
                        self._sample("C-ALLOC-NEED", 0)
                        if self._reset_seen and self._cycles_since_reset > 0:
                            self._sample("C-RESET-POOL", 3)
                    if ready[lane] == 0:
                        self._sample("C-ALLOC-NEED", 3)
                else:
                    if flushed:
                        self._if(
                            "C-ALLOC-NEED",
                            2,
                            ready[lane] == 1,
                        )
                    else:
                        self._if(
                            "C-ALLOC-NEED",
                            1,
                            ready[lane] == 1,
                        )
                if need[lane] and offsets[lane] is not None:
                    offset = offsets[lane]
                    if offset in (0, 1, 2):
                        self._sample("C-ALLOC-READY", offset)
                    if ready[lane] == 0:
                        self._sample("C-ALLOC-READY", 4)
            if any(
                need[l] and ready[l] == 1 for l in range(LANE_COUNT)
            ) and any(
                qv[l] and not need[l] and ready[l] == 1
                for l in range(LANE_COUNT)
            ):
                self._sample("C-ALLOC-READY", 3)
            if any(qv):
                accept_count = sum(1 for l in range(LANE_COUNT) if obs_accept[l])
                self._sample("C-ALLOC-READY", 5 + accept_count)
            if any(
                obs_accept[l] and lq_full == 0 and pre_alloc_cnt < 91
                for l in range(LANE_COUNT)
            ):
                self._sample("C-ALLOC-WRITE", 2)

            # ---------------- capacity thresholds / ready separation ----------------
            if pre_alloc_cnt == 89 and lq_full == 0:
                self._sample("C-CAP-LQFULL", 0)
            if pre_alloc_cnt == 90 and lq_full == 0:
                self._sample("C-CAP-LQFULL", 1)
            if pre_alloc_cnt == 91 and lq_full == 1:
                self._sample("C-CAP-LQFULL", 2)
            if pre_alloc_cnt == 92 and lq_full == 1:
                self._sample("C-CAP-LQFULL", 3)
            if self._prev_lq_full == 1 and lq_full == 0:
                self._sample("C-CAP-LQFULL", 4)
                self._sample("C-DRAIN-LDWBP", 3)
            if lq_full == 1 and any(
                obs_accept[l] for l in range(LANE_COUNT)
            ):
                self._sample("C-CAP-LQFULL", 5)
            if pre_alloc_cnt >= 89 and any(
                need[l] and ready[l] == 1 for l in range(LANE_COUNT)
            ):
                self._sample("C-CAP-READY", 0)
            if pre_alloc_cnt >= 89 and any(
                need[l] and ready[l] == 0 for l in range(LANE_COUNT)
            ):
                self._sample("C-CAP-READY", 1)
            if pre.free_count < 6 and any(
                need[l] and ready[l] == 1 for l in range(LANE_COUNT)
            ):
                self._sample("C-CAP-READY", 2)
            offset_short_nack = any(
                need[l]
                and offsets[l] is not None
                and offsets[l] >= 1
                and ready[l] == 0
                for l in range(LANE_COUNT)
            )
            lower_offset_accept = any(
                need[l] and offsets[l] == 0 and ready[l] == 1
                for l in range(LANE_COUNT)
            )
            if offset_short_nack and lower_offset_accept:
                self._sample("C-CAP-READY", 3)

            # ---------------- LQ ring age / ldWbPtr drain ----------------
            for lane in range(LANE_COUNT):
                query = inputs.queries[lane]
                if query is None:
                    continue
                ring_after = is_after_lq(query.lq, wb)
                naive_after = query.lq.value > wb.value
                flushed = rob_need_flush(query.rob, redirect)
                if (
                    need[lane]
                    and wb.flag == 0
                    and wb.value == 119
                    and query.lq.flag == 1
                    and query.lq.value == 0
                    and ready[lane] == 1
                ):
                    self._sample("C-AGE-LQ", 0)
                if (
                    not need[lane]
                    and not flushed
                    and wb.flag == 0
                    and wb.value == 119
                    and query.lq.flag == 0
                    and query.lq.value < 119
                    and ready[lane] == 1
                ):
                    self._sample("C-AGE-LQ", 1)
                if (ring_after and not flushed) != (naive_after and not flushed):
                    self._sample("C-AGE-LQ", 3)
            if any("wb" in causes for causes in freed_causes.values()):
                self._sample("C-AGE-LQ", 2)
                self._drained_wb_seen = True

            # ---------------- redirect / race outcome classes ----------------
            if redirect is not None and any(
                "redirect" in causes for causes in freed_causes.values()
            ):
                self._sample("C-DRAIN-REDIRECT", 0)
            for lane in range(LANE_COUNT):
                query = inputs.queries[lane]
                if query is None:
                    continue
                flushed = rob_need_flush(query.rob, redirect)
                if flushed and need[lane] == 0 and ready[lane] == 1:
                    self._sample("C-DRAIN-REDIRECT", 1)
            if freed_causes:
                cause_types: set[str] = set()
                for causes in freed_causes.values():
                    cause_types.update(causes)
                if len(cause_types) >= 2:
                    self._sample("C-RACE-SAMECYCLE", 2)
                if any(len(causes) >= 2 for causes in freed_causes.values()):
                    self._sample("C-RACE-SAMECYCLE", 3)
                if any(obs_accept):
                    freed_set = set(result.freed_slots)
                    alloc_set = {s for s in alloc_slots if s is not None}
                    if freed_set.isdisjoint(alloc_set):
                        self._sample("C-RACE-SAMECYCLE", 4)

            # ---------------- revoke history / no-op classes ----------------
            for lane in range(LANE_COUNT):
                if inputs.revoke_last[lane]:
                    if pre.prev_accepted[lane]:
                        target = pre.prev_alloc_index[lane]
                        if 0 <= target < len(pre.allocated) and pre.allocated[target]:
                            self._sample("C-REVOKE-HIST", 0)
                        elif target in self._freed_by_revoke_slots:
                            self._sample("C-REVOKE-NOOP", 2)
                        else:
                            self._sample("C-REVOKE-NOOP", 1)
                    else:
                        self._sample("C-REVOKE-NOOP", 0)
                if inputs.revoke_last_last[lane]:
                    if pre.prevprev_accepted[lane]:
                        target = pre.prevprev_alloc_index[lane]
                        if 0 <= target < len(pre.allocated) and pre.allocated[target]:
                            self._sample("C-REVOKE-HIST", 1)
                        elif target in self._freed_by_revoke_slots:
                            self._sample("C-REVOKE-NOOP", 2)
                        else:
                            self._sample("C-REVOKE-NOOP", 1)
                    else:
                        self._sample("C-REVOKE-NOOP", 0)
                if (
                    inputs.revoke_last[lane] or inputs.revoke_last_last[lane]
                ) and obs_accept[lane]:
                    self._sample("C-REVOKE-NOOP", 3)

            # ---------------- FreeList recovery latency ----------------
            if any(need[l] and ready[l] == 0 for l in range(LANE_COUNT)):
                pass
            if self._prev_need_ready0 and any(
                need[l] and ready[l] == 1 for l in range(LANE_COUNT)
            ):
                self._sample("C-DRAIN-REUSE", 0)

            # ---------------- performance pipelines ----------------
            if pipeline_known and len(self._obs_history) >= 2:
                two_back = self._obs_history[-2]
                pred0 = int(two_back["fire_count"])
                if perf0 == pred0 and (perf0 & 0x3C) == 0:
                    self._sample("C-PERF-0", pred0)
                    self._sample("C-PERF-0", 6)
                    if two_back["any_ready0_valid"]:
                        self._sample("C-PERF-0", 4)
                    if two_back["fire_not_accepted"]:
                        self._sample("C-PERF-0", 5)
                pred1 = int(two_back["nuke_count"])
                if perf1 == pred1 and (perf1 & 0x3C) == 0:
                    self._sample("C-PERF-1", pred1)
                    self._sample("C-PERF-1", 6)
                    if two_back["any_resp_valid_zero"]:
                        self._sample("C-PERF-1", 4)
                    if pred1 > 0 and len(self._obs_history) >= 3:
                        if int(self._obs_history[-3]["nuke_count"]) > 0:
                            self._sample("C-PERF-1", 5)

            # ---------------- response outcome classes ----------------
            any_resp_valid_now = any(
                resp_valid[l] == 1 for l in range(LANE_COUNT)
            )
            if any(
                resp_valid[l] == 0 for l in range(LANE_COUNT)
            ):
                self._sample("C-NUKE-DC", 0)
            if pipeline_known and any_resp_valid_now:
                self._sample("C-NUKE-DC", 1)
            if (
                pipeline_known
                and any_resp_valid_now
                and len(self._obs_history) >= 2
                and not self._obs_history[-1]["any_resp_valid"]
                and self._obs_history[-2]["any_resp_valid"]
            ):
                self._sample("C-NUKE-DC", 2)
            for lane in range(LANE_COUNT):
                pend = self._pending[lane]
                if pend is None:
                    if resp_valid[lane] == 0:
                        self._sample("C-NUKE-RESP", 4)
                    continue
                if resp_valid[lane] != 1:
                    continue
                query = pend["query"]
                flushed = pend["flushed"]
                if pend["need"] and pend["ready"] == 1:
                    self._sample("C-NUKE-RESP", 0)
                elif pend["need"] and pend["ready"] == 0:
                    self._sample("C-NUKE-RESP", 1)
                elif flushed:
                    self._sample("C-NUKE-RESP", 2)
                elif not pend["need"]:
                    self._sample("C-NUKE-RESP", 3)
                if flushed:
                    self._sample("C-DRAIN-REDIRECT", 3)
                if pend["first_after_reset"]:
                    self._sample("C-RESET-WARMUP", 3)
                    self._sample("C-IDLE-WARMUP", 3)
                if not pipeline_known:
                    continue
                ctx = pend["match"]
                qhash = ctx["qhash"]
                probe = not pend["need"]
                actual_nuke = int(nuke[lane])
                pend_freed_slots = pend["freed_slots"]
                pend_freed_causes = pend["freed_causes"]
                if actual_nuke == 1:
                    released_younger = ctx["released_younger"]
                    matched = released_younger[0] if released_younger else None
                    meta = matched["meta"] if matched is not None else None
                    if meta is not None and meta.paddr != query.paddr:
                        self._sample("C-NUKE-MATCH", 5)
                    else:
                        self._sample("C-NUKE-MATCH", 0)
                    if probe and pend["pre_alloc_cnt"] > 0:
                        self._sample("C-ALLOC-NEED", 4)
                        self._sample("C-ALLOC-WRITE", 0)
                    if pend["post_reset"]:
                        self._sample("C-RESET-POOL", 4)
                    if meta is not None:
                        if query.paddr == meta.paddr:
                            self._sample("C-HASH-ENCODE", 3)
                        elif cacheline(query.paddr) == cacheline(meta.paddr):
                            self._sample("C-HASH-ENCODE", 0)
                        else:
                            self._sample("C-HASH-ENCODE", 1)
                            if meta.hash == qhash:
                                self._sample("C-HASH-COLLISION", 0)
                        if (
                            pend["release_n2_hash_match"]
                            and meta.alloc_cycle < pend["release_n2_cycle"]
                        ):
                            self._sample("C-RELEASE-EXISTING", 1)
                        if not (
                            pend["release_n1_hash_match"]
                            or pend["release_n2_hash_match"]
                        ):
                            self._sample("C-RELEASE-EXISTING", 2)
                        if meta.nc == 1:
                            self._sample("C-RELEASE-INIT", 0)
                        if (
                            meta.nc == 0
                            and meta.data_valid == 1
                            and meta.release_hit_full_line
                            and meta.release_distance in (0, 1)
                        ):
                            self._sample("C-HASH-COLLISION", 2)
                            if meta.release_distance == 0:
                                self._sample("C-RELEASE-INIT", 2)
                            else:
                                self._sample("C-RELEASE-INIT", 3)
                        if (
                            meta.rob.flag != query.rob.flag
                            and rob_is_after_slot(meta.rob, query.rob)
                        ):
                            self._sample("C-AGE-ROB", 0)
                        same_slot = (
                            meta.rob.flag == query.rob.flag
                            and meta.rob.value == query.rob.value
                        )
                        if (
                            same_slot
                            and meta.rob.is_former == 0
                            and query.rob.is_former == 1
                        ):
                            self._sample("C-AGE-ROB", 1)
                        if meta.generation > 1:
                            self._sample("C-DRAIN-REUSE", 3)
                        if (
                            last_idle_before is not None
                            and meta.alloc_cycle
                            < last_idle_before
                            < pend["query_cycle"]
                        ):
                            self._sample("C-IDLE-HOLD", 3)
                    if matched is not None:
                        slot = matched["slot"]
                        causes = pend_freed_causes.get(slot, set())
                        if "wb" in causes:
                            self._sample("C-DRAIN-LDWBP", 0)
                        if "redirect" in causes:
                            self._sample("C-DRAIN-REDIRECT", 2)
                        if slot in pend_freed_slots:
                            self._sample("C-RACE-SAMECYCLE", 1)
                    if self._drained_wb_seen and meta is not None:
                        self._sample("C-DRAIN-LDWBP", 2)
                    self._positive_probe_contexts.add((qhash, query.rob))
                else:
                    same_hash = ctx["same_hash"]
                    hash_released = ctx["hash_released"]
                    hash_younger_unreleased = ctx["hash_younger_unreleased"]
                    hash_released_not_younger = ctx["hash_released_not_younger"]
                    any_released = ctx["any_released"]
                    if not hash_released and any_released:
                        self._sample("C-NUKE-MATCH", 1)
                        self._sample("C-ALLOC-WRITE", 1)
                        self._sample("C-HASH-COLLISION", 1)
                    if hash_released_not_younger:
                        self._sample("C-NUKE-MATCH", 2)
                    if hash_younger_unreleased:
                        self._sample("C-NUKE-MATCH", 3)
                        if query.data_valid == 0 and query.nc == 0:
                            self._sample("C-NUKE-MATCH", 4)
                    if (qhash, query.rob) in self._reset_cleared_contexts:
                        self._sample("C-RESET-POOL", 2)
                    if probe and any(
                        ident_cycle < pend["query_cycle"]
                        and ident_hash == qhash
                        and rob_is_after_slot(ident_rob, query.rob)
                        for ident_cycle, ident_hash, ident_rob in self._nonaccepted_identities
                    ):
                        self._sample("C-ALLOC-NEED", 5)
                    if any(
                        r["released"]
                        and rob_is_after_slot(r["rob"], query.rob)
                        and r["meta"] is not None
                        and (query.paddr ^ r["meta"].paddr).bit_count() == 1
                        and ((query.paddr ^ r["meta"].paddr).bit_length() - 1) >= 6
                        and r["hash"] != qhash
                        for r in ctx["records"]
                    ):
                        self._sample("C-HASH-ENCODE", 2)
                    if pend["release_n1_hash_match"] and hash_younger_unreleased:
                        self._sample("C-RELEASE-EXISTING", 0)
                    for r in hash_younger_unreleased:
                        meta = r["meta"]
                        if meta is None:
                            continue
                        if meta.overwrote_released:
                            self._sample("C-RELEASE-EXISTING", 3)
                        if meta.nc == 0 and meta.data_valid == 0:
                            self._sample("C-RELEASE-INIT", 1)
                        if meta.same_hash_diff_line_release:
                            self._sample("C-HASH-COLLISION", 3)
                        if meta.release_distance in (2, 3):
                            if meta.release_distance == 2:
                                self._sample("C-RELEASE-INIT", 4)
                            else:
                                self._sample("C-RELEASE-INIT", 5)
                            self._sample("C-RACE-REUSE", 1)
                    for r in hash_released_not_younger:
                        if (
                            r["rob"].flag == query.rob.flag
                            and r["rob"].value == query.rob.value
                        ):
                            if (
                                r["rob"].is_former == 1
                                and query.rob.is_former == 0
                            ):
                                self._sample("C-AGE-ROB", 2)
                            elif r["rob"].is_former == query.rob.is_former:
                                self._sample("C-AGE-ROB", 3)
                    if qhash in self._revoked_hashes:
                        self._sample("C-REVOKE-HIST", 2)
                    if qhash in self._drained_wb_hashes:
                        self._sample("C-DRAIN-LDWBP", 1)
                    if qhash in self._freed_hashes:
                        self._sample("C-DRAIN-REUSE", 2)
                        self._sample("C-RACE-REUSE", 2)
                    if probe and any(
                        qhash == item for item in pend["same_cycle_accepted"]
                    ):
                        self._sample("C-RACE-SAMECYCLE", 0)

            # ---------------- build pending context for this cycle's queries ----------------
            same_cycle_accepted = [
                partial_paddr_hash(inputs.queries[l].paddr)
                for l in range(LANE_COUNT)
                if obs_accept[l] and inputs.queries[l] is not None
            ]
            new_pending: list[Optional[dict]] = [None, None, None]
            first_after_reset = self._reset_seen and not self._had_query_since_reset
            for lane in range(LANE_COUNT):
                query = inputs.queries[lane]
                if query is None:
                    continue
                flushed = rob_need_flush(query.rob, redirect)
                ctx = self._record_context(pre, self._slot_meta, query)
                qhash = ctx["qhash"]
                rel_n1 = release_history[-1] if len(release_history) >= 1 else None
                rel_n2 = release_history[-2] if len(release_history) >= 2 else None
                new_pending[lane] = {
                    "query": query,
                    "query_cycle": cycle,
                    "need": bool(need[lane]),
                    "ready": int(ready[lane]),
                    "flushed": bool(flushed),
                    "match": ctx,
                    "pre_alloc_cnt": pre_alloc_cnt,
                    "freed_slots": set(result.freed_slots),
                    "freed_causes": freed_causes,
                    "same_cycle_accepted": same_cycle_accepted,
                    "first_after_reset": bool(first_after_reset),
                    "post_reset": bool(self._reset_seen),
                    "release_n1_hash_match": bool(
                        rel_n1 is not None
                        and partial_paddr_hash(rel_n1) == qhash
                    ),
                    "release_n2_hash_match": bool(
                        rel_n2 is not None
                        and partial_paddr_hash(rel_n2) == qhash
                    ),
                    "release_n2_cycle": cycle - 2,
                }
            if any(qv):
                self._had_query_since_reset = True

            # ---------------- independent slot provenance updates ----------------
            for slot, causes in freed_causes.items():
                if not (0 <= slot < len(pre.hashes)):
                    continue
                old_hash = int(pre.hashes[slot])
                self._freed_hashes.add(old_hash)
                if "wb" in causes:
                    self._drained_wb_hashes.add(old_hash)
                if "revoke_last" in causes or "revoke_last_last" in causes:
                    self._freed_by_revoke_slots.add(slot)
                    self._revoked_hashes.add(old_hash)
                self._slot_last_released[slot] = bool(pre.released[slot])
                self._slot_meta.pop(slot, None)
            for lane in range(LANE_COUNT):
                if not obs_accept[lane]:
                    continue
                query = inputs.queries[lane]
                slot = alloc_slots[lane]
                if query is None or slot is None:
                    continue
                gen = self._generation.get(slot, 0) + 1
                self._generation[slot] = gen
                line = cacheline(query.paddr)
                qhash = partial_paddr_hash(query.paddr)
                rel_cur = release.paddr if release is not None else None
                rel_prev = release_history[-1] if len(release_history) >= 1 else None
                rel_p2 = release_history[-2] if len(release_history) >= 2 else None
                rel_p3 = release_history[-3] if len(release_history) >= 3 else None
                distance: Optional[int] = None
                full_hit = False
                if rel_cur is not None and cacheline(rel_cur) == line:
                    distance = 0
                    full_hit = True
                elif rel_prev is not None and cacheline(rel_prev) == line:
                    distance = 1
                    full_hit = True
                elif rel_p2 is not None and cacheline(rel_p2) == line:
                    distance = 2
                elif rel_p3 is not None and cacheline(rel_p3) == line:
                    distance = 3
                same_hash_diff = any(
                    p is not None
                    and partial_paddr_hash(p) == qhash
                    and cacheline(p) != line
                    for p in (rel_cur, rel_prev)
                )
                init_released = bool(query.nc) or (
                    bool(query.data_valid) and full_hit
                )
                old_released = self._slot_last_released.get(slot, False)
                overwrote = old_released and not init_released
                self._slot_meta[slot] = SlotMeta(
                    paddr=int(query.paddr),
                    rob=query.rob,
                    lq=query.lq,
                    hash=int(qhash),
                    nc=int(query.nc),
                    data_valid=int(query.data_valid),
                    generation=int(gen),
                    alloc_cycle=int(cycle),
                    release_distance=distance,
                    release_hit_full_line=bool(full_hit),
                    same_hash_diff_line_release=bool(same_hash_diff),
                    overwrote_released=bool(overwrote),
                )
                if slot in self._freed_by_revoke_slots:
                    self._sample("C-REVOKE-HIST", 3)
                    self._freed_by_revoke_slots.discard(slot)
                if gen > 1:
                    self._reused_slot_seen = True
                    self._sample("C-DRAIN-REUSE", 1)
                    self._sample("C-RACE-REUSE", 0)
                    self._sample("C-RACE-REUSE", 3)
            for lane in range(LANE_COUNT):
                query = inputs.queries[lane]
                if query is None or obs_accept[lane]:
                    continue
                self._nonaccepted_identities.append(
                    (cycle, partial_paddr_hash(query.paddr), query.rob)
                )
            if len(self._nonaccepted_identities) > 128:
                del self._nonaccepted_identities[:-128]

        # ---------------- common history tail ----------------
        self._release_history.append(
            release.paddr if release is not None else None
        )
        if len(self._release_history) > 8:
            del self._release_history[:-8]
        fire_count = sum(
            1
            for l in range(LANE_COUNT)
            if qv[l] and ready[l] == 1
        )
        nuke_count = sum(
            1
            for l in range(LANE_COUNT)
            if resp_valid[l] == 1 and nuke[l] == 1
        )
        self._obs_history.append(
            {
                "cycle": cycle,
                "fire_count": int(fire_count),
                "nuke_count": int(nuke_count),
                "any_ready0_valid": any(
                    qv[l] and ready[l] == 0 for l in range(LANE_COUNT)
                ),
                "fire_not_accepted": any(
                    qv[l] and ready[l] == 1 and not obs_accept[l]
                    for l in range(LANE_COUNT)
                ),
                "any_resp_valid_zero": any(
                    resp_valid[l] == 0 for l in range(LANE_COUNT)
                ),
                "any_resp_valid": any(
                    resp_valid[l] == 1 for l in range(LANE_COUNT)
                ),
            }
        )
        if len(self._obs_history) > 8:
            del self._obs_history[:-8]
        if not inputs.reset:
            self._pending = new_pending
        self._prev_lq_full = lq_full
        self._prev_need_ready0 = any(
            need[l] and ready[l] == 0 for l in range(LANE_COUNT)
        )
        self._prev_reset = bool(inputs.reset)

    # ------------------------------------------------------------------
    # Completion obligation hook
    # ------------------------------------------------------------------

    def on_finish(self, summary: Any) -> None:
        """Sample the settled-lifecycle outcome when finish closes cleanly."""
        if (
            summary.pending_responses == 0
            and summary.failed == 0
            and summary.cycles_checked > 0
        ):
            self._sample("C-ALLOC-WRITE", 3)
