"""Independent reference model for LoadQueueRAR public behavior.

The model is built from the declared behavior in
`docs/spec/design/LoadQueueRAR.md` and the verification contract
`docs/spec/verification/LoadQueueRAR.md`.  It predicts every exported output
(`req_ready`, `resp_valid`, `resp_bits_nuke`, `lqFull`, `perf_0_value`,
`perf_1_value`) from the captured input history using independent algorithms:

* 16-bit partial-address hash folding (ignore low 6 cacheline bits);
* 160-entry ROB and 120-entry LQ circular pointer comparisons;
* independent record/release/free-list ledger.

It never reads DUT internal signals.  All expectations remain `inferred` /
`open` where the design specification records OPEN items (for example the
release window OPEN-4, reset warmup OPEN-7, and stale-release candidate).
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Optional

from transactions import (
    CycleInputs,
    LANE_COUNT,
    LqPtr,
    RAR_ENTRIES,
    QueryRequest,
    Redirect,
    RobPtr,
    TransactionError,
)


PADDR_BITS = 48
CACHELINE_OFFSET = 6
PARTIAL_HASH_BITS = 16
PARTIAL_HASH_STRIDE = 6
LOW_BITS = (PARTIAL_HASH_BITS - PARTIAL_HASH_STRIDE) // 2
HIGH_BITS = PARTIAL_HASH_BITS - LOW_BITS
FREE_WINDOW_SIZE = 6


def partial_paddr_hash(paddr: int) -> int:
    """Independent 16-bit partial-address hash folding from the spec."""
    if isinstance(paddr, bool) or not isinstance(paddr, int):
        raise TransactionError(f"paddr must be an integer, got {paddr!r}")
    if paddr < 0 or paddr >= (1 << PADDR_BITS):
        raise TransactionError("paddr is outside 48-bit range")
    low = 0
    for index in range(LOW_BITS):
        bit = ((paddr >> (PARTIAL_HASH_STRIDE + index)) & 1) ^ (
            (paddr >> (PARTIAL_HASH_BITS - 1 - index)) & 1
        )
        low |= bit << index
    high = 0
    for index in range(HIGH_BITS):
        bit = 0
        for group in range(4):
            source = index + PARTIAL_HASH_STRIDE + 11 * group
            if source < PADDR_BITS:
                bit ^= (paddr >> source) & 1
        high |= bit << index
    return (high << LOW_BITS) | low


def cacheline(paddr: int) -> int:
    return (paddr >> CACHELINE_OFFSET) & ((1 << (PADDR_BITS - CACHELINE_OFFSET)) - 1)


def is_after_lq(a: LqPtr, b: LqPtr) -> bool:
    return bool(a.flag ^ b.flag ^ int(a.value > b.value))


def is_before_lq(a: LqPtr, b: LqPtr) -> bool:
    return bool(a.flag ^ b.flag ^ int(a.value < b.value))


def rob_need_flush(entry: RobPtr, redirect: Optional[Redirect]) -> bool:
    if redirect is None:
        return False
    same_entry = entry.flag == redirect.rob.flag and entry.value == redirect.rob.value
    same_former = entry.is_former == redirect.rob.is_former
    level_match = bool(redirect.level) and same_entry and same_former
    after_redirect = bool(
        entry.flag ^ redirect.rob.flag ^ int(entry.value > redirect.rob.value)
    )
    same_slot_former_flush = (
        same_entry and not entry.is_former and bool(redirect.rob.is_former)
    )
    return bool(level_match or after_redirect or same_slot_former_flush)


def rob_is_after_slot(entry: RobPtr, query: RobPtr) -> bool:
    flag_xor = entry.flag ^ query.flag
    value_gt = int(entry.value > query.value)
    same_slot = entry.flag == query.flag and entry.value == query.value
    former_to_latter = same_slot and not entry.is_former and bool(query.is_former)
    return bool(flag_xor ^ value_gt) or former_to_latter


def deq_not_block(ld_wb_ptr: LqPtr, entry_lq: LqPtr) -> bool:
    """True when entry_lq is not before ld_wb_ptr (eligible for drain)."""
    return bool(
        ld_wb_ptr.flag ^ entry_lq.flag ^ int(ld_wb_ptr.value >= entry_lq.value)
    )


@dataclass(frozen=True)
class ExpectedOutputs:
    req_ready: tuple[int, int, int]
    resp_valid: tuple[int, int, int]
    resp_nuke: tuple[int, int, int]
    lq_full: int
    perf0: int
    perf1: int


@dataclass(frozen=True)
class StepResult:
    expected: ExpectedOutputs
    need_enqueue: tuple[int, int, int]
    accepted: tuple[int, int, int]
    alloc_slots: tuple[Optional[int], Optional[int], Optional[int]]
    fire_count: int
    nuke_count: int
    freed_slots: tuple[int, ...]
    query_nuke: tuple[int, int, int]


class LoadQueueRARModel:
    """Cycle-accurate independent ledger for the real LoadQueueRAR DUT."""

    def __init__(self) -> None:
        self.reset()

    def reset(self) -> None:
        """Reset model state (candidate full reset + idle warmup, OPEN-7)."""
        self.allocated: list[bool] = [False] * RAR_ENTRIES
        self.uop_rob: list[Optional[RobPtr]] = [None] * RAR_ENTRIES
        self.uop_lq: list[Optional[LqPtr]] = [None] * RAR_ENTRIES
        self.hash: list[int] = [0] * RAR_ENTRIES
        self.released: list[bool] = [False] * RAR_ENTRIES
        self.release_mark_reg: list[bool] = [False] * RAR_ENTRIES
        self.release2_valid: int = 0
        self.release2_paddr: int = 0
        self.resp_valid_reg: list[int] = [0, 0, 0]
        self.nuke_reg: list[int] = [0, 0, 0]
        self.prev_accepted: list[int] = [0, 0, 0]
        self.prev_alloc_index: list[int] = [0, 0, 0]
        self.prevprev_accepted: list[int] = [0, 0, 0]
        self.prevprev_alloc_index: list[int] = [0, 0, 0]
        self.perf0_reg: int = 0
        self.perf0_reg1: int = 0
        self.perf1_reg: int = 0
        self.perf1_reg1: int = 0
        self.free_window: list[int] = list(range(FREE_WINDOW_SIZE))
        self.free_head: int = 0
        self.free_tail: int = 0
        self.free_count: int = FREE_WINDOW_SIZE
        self.free_reserved: int = (1 << FREE_WINDOW_SIZE) - 1
        self.cycle_count: int = 0
        self.pipeline_known: bool = True

    def _apply_async_reset(self) -> None:
        self.allocated = [False] * RAR_ENTRIES
        self.released = [False] * RAR_ENTRIES
        self.prev_accepted = [0, 0, 0]
        self.free_window = list(range(FREE_WINDOW_SIZE))
        self.free_head = 0
        self.free_tail = 0
        self.free_count = FREE_WINDOW_SIZE
        self.free_reserved = (1 << FREE_WINDOW_SIZE) - 1

    def pending_responses(self) -> int:
        """Number of one-cycle responses still owed after the last cycle."""
        return sum(self.resp_valid_reg)

    def free_window_snapshot(self) -> tuple[int, ...]:
        return tuple(
            self.free_window[(self.free_head + offset) % FREE_WINDOW_SIZE]
            for offset in range(self.free_count)
        )

    def _query_nuke(self, query: QueryRequest) -> int:
        query_hash = partial_paddr_hash(query.paddr)
        for index in range(RAR_ENTRIES):
            if not self.allocated[index]:
                continue
            entry_rob = self.uop_rob[index]
            if entry_rob is None:
                continue
            if not self.released[index]:
                continue
            if self.hash[index] != query_hash:
                continue
            if rob_is_after_slot(entry_rob, query.rob):
                return 1
        return 0

    def step(self, inputs: CycleInputs) -> StepResult:
        if not isinstance(inputs, CycleInputs):
            raise TypeError("LoadQueueRARModel.step expects CycleInputs")
        if inputs.reset:
            self._apply_async_reset()

        # ---- Outputs visible in this cycle, computed from pre-edge state ----
        req_valid = [1 if query is not None else 0 for query in inputs.queries]
        need_enqueue = [0, 0, 0]
        accepted = [0, 0, 0]
        alloc_slots: list[Optional[int]] = [None, None, None]
        ready = [1, 1, 1]
        need_count = 0
        for lane in range(LANE_COUNT):
            query = inputs.queries[lane]
            need = 0
            if query is not None:
                after_wb = is_after_lq(query.lq, inputs.ld_wb_ptr)
                not_flushed = not rob_need_flush(query.rob, inputs.redirect)
                need = 1 if (after_wb and not_flushed) else 0
            need_enqueue[lane] = need
            if need:
                offset = need_count
                can_allocate = offset < self.free_count
                ready[lane] = 1 if can_allocate else 0
                if can_allocate:
                    accepted[lane] = 1
                    alloc_slots[lane] = self.free_window[
                        (self.free_head + offset) % FREE_WINDOW_SIZE
                    ]
                need_count += 1
            else:
                ready[lane] = 1

        lq_full = 1 if (RAR_ENTRIES - sum(self.allocated)) < FREE_WINDOW_SIZE else 0
        resp_valid = tuple(self.resp_valid_reg)
        resp_nuke = tuple(self.nuke_reg)
        perf0 = self.perf0_reg1 & 0x3F
        perf1 = self.perf1_reg1 & 0x3F
        fire_count = sum(1 for lane in range(LANE_COUNT) if req_valid[lane] and ready[lane])
        nuke_count = sum(
            1 for lane in range(LANE_COUNT) if resp_valid[lane] and resp_nuke[lane]
        )
        query_nuke = [
            self._query_nuke(inputs.queries[lane])
            if inputs.queries[lane] is not None
            else self.nuke_reg[lane]
            for lane in range(LANE_COUNT)
        ]
        expected = ExpectedOutputs(
            req_ready=tuple(ready),
            resp_valid=resp_valid,
            resp_nuke=resp_nuke,
            lq_full=lq_full,
            perf0=perf0,
            perf1=perf1,
        )

        # ---- Pre-edge state copies for the next-edge update ----
        old_allocated = list(self.allocated)
        old_released = list(self.released)
        old_uop_rob = list(self.uop_rob)
        old_uop_lq = list(self.uop_lq)
        old_hash = list(self.hash)
        old_release_mark = list(self.release_mark_reg)
        old_free_window = list(self.free_window)
        old_free_head = self.free_head
        old_free_tail = self.free_tail
        old_free_count = self.free_count
        old_free_reserved = self.free_reserved

        release_match = [False] * RAR_ENTRIES
        if inputs.release is not None:
            release_hash = partial_paddr_hash(inputs.release.paddr)
            for index in range(RAR_ENTRIES):
                if old_allocated[index] and old_hash[index] == release_hash:
                    release_match[index] = True

        freed: set[int] = set()
        if not inputs.reset:
            for index in range(RAR_ENTRIES):
                if not old_allocated[index]:
                    continue
                entry_lq = old_uop_lq[index]
                entry_rob = old_uop_rob[index]
                if entry_lq is None or entry_rob is None:
                    continue
                if deq_not_block(inputs.ld_wb_ptr, entry_lq) or rob_need_flush(
                    entry_rob, inputs.redirect
                ):
                    freed.add(index)
            for lane in range(LANE_COUNT):
                if inputs.revoke_last[lane] and self.prev_accepted[lane]:
                    target = self.prev_alloc_index[lane]
                    if 0 <= target < RAR_ENTRIES and old_allocated[target]:
                        freed.add(target)
                if inputs.revoke_last_last[lane] and self.prevprev_accepted[lane]:
                    target = self.prevprev_alloc_index[lane]
                    if 0 <= target < RAR_ENTRIES and old_allocated[target]:
                        freed.add(target)

        # ---- Build next state ----
        next_allocated = list(old_allocated)
        next_released = [
            bool(old_released[index] or old_release_mark[index])
            for index in range(RAR_ENTRIES)
        ]
        next_uop_rob = list(old_uop_rob)
        next_uop_lq = list(old_uop_lq)
        next_hash = list(old_hash)

        if inputs.reset:
            next_allocated = [False] * RAR_ENTRIES
            next_released = [False] * RAR_ENTRIES
        else:
            for index in freed:
                next_allocated[index] = False
            for lane in range(LANE_COUNT):
                if not accepted[lane]:
                    continue
                slot = alloc_slots[lane]
                assert slot is not None
                if old_allocated[slot]:
                    raise RuntimeError(
                        f"free-list returned already allocated slot {slot}"
                    )
                query = inputs.queries[lane]
                assert query is not None
                next_allocated[slot] = True
                next_uop_rob[slot] = query.rob
                next_uop_lq[slot] = query.lq
                next_hash[slot] = partial_paddr_hash(query.paddr)
                line = cacheline(query.paddr)
                release_hit = (
                    (bool(self.release2_valid) and line == cacheline(self.release2_paddr))
                    or (
                        inputs.release is not None
                        and line == cacheline(inputs.release.paddr)
                    )
                )
                init_released = bool(query.nc) or (
                    bool(query.data_valid) and release_hit
                )
                next_released[slot] = init_released

        next_release_mark = [False] * RAR_ENTRIES if inputs.reset else release_match
        next_release2_valid = 1 if inputs.release is not None else 0
        next_release2_paddr = (
            inputs.release.paddr if inputs.release is not None else self.release2_paddr
        )
        next_resp_valid = [1 if inputs.queries[lane] is not None else 0 for lane in range(LANE_COUNT)]
        next_nuke = [
            int(query_nuke[lane]) if req_valid[lane] else self.nuke_reg[lane]
            for lane in range(LANE_COUNT)
        ]
        next_prev_accepted = [0, 0, 0] if inputs.reset else list(accepted)
        next_prev_alloc_index = list(self.prev_alloc_index)
        if not inputs.reset:
            for lane in range(LANE_COUNT):
                if accepted[lane]:
                    next_prev_alloc_index[lane] = alloc_slots[lane]
        next_prevprev_accepted = list(self.prev_accepted)
        next_prevprev_alloc_index = list(self.prevprev_alloc_index)
        for lane in range(LANE_COUNT):
            if self.prev_accepted[lane]:
                next_prevprev_alloc_index[lane] = self.prev_alloc_index[lane]

        next_perf0_reg = fire_count & 0x3
        next_perf0_reg1 = self.perf0_reg
        next_perf1_reg = nuke_count & 0x3
        next_perf1_reg1 = self.perf1_reg

        # ---- Free-list window update (uses pre-edge free bitmap) ----
        if inputs.reset:
            next_window = list(range(FREE_WINDOW_SIZE))
            next_head = 0
            next_tail = 0
            next_count = FREE_WINDOW_SIZE
            next_reserved = (1 << FREE_WINDOW_SIZE) - 1
        else:
            candidates = [
                index
                for index in range(RAR_ENTRIES)
                if not old_allocated[index]
                and not ((old_free_reserved >> index) & 1)
            ]
            refill_count = 0
            if candidates and old_free_count < 6:
                refill_count = 1
            if len(candidates) >= 2 and old_free_count < 5:
                refill_count = 2
            if len(candidates) >= 3 and old_free_count < 4:
                refill_count = 3
            selected = candidates[:refill_count]
            allocate_count = sum(accepted)
            next_window = list(old_free_window)
            for position, slot in enumerate(selected):
                next_window[(old_free_tail + position) % FREE_WINDOW_SIZE] = slot
            next_head = (old_free_head + allocate_count) % FREE_WINDOW_SIZE
            next_tail = (old_free_tail + refill_count) % FREE_WINDOW_SIZE
            next_count = old_free_count + refill_count - allocate_count
            next_reserved = old_free_reserved
            for lane in range(LANE_COUNT):
                if accepted[lane]:
                    slot = alloc_slots[lane]
                    assert slot is not None
                    next_reserved &= ~(1 << slot)
            for slot in selected:
                next_reserved |= 1 << slot

        # ---- Commit next state ----
        self.allocated = next_allocated
        self.released = next_released
        self.uop_rob = next_uop_rob
        self.uop_lq = next_uop_lq
        self.hash = next_hash
        self.release_mark_reg = next_release_mark
        self.release2_valid = next_release2_valid
        self.release2_paddr = next_release2_paddr
        self.resp_valid_reg = next_resp_valid
        self.nuke_reg = next_nuke
        self.prev_accepted = next_prev_accepted
        self.prev_alloc_index = next_prev_alloc_index
        self.prevprev_accepted = next_prevprev_accepted
        self.prevprev_alloc_index = next_prevprev_alloc_index
        self.perf0_reg = next_perf0_reg
        self.perf0_reg1 = next_perf0_reg1
        self.perf1_reg = next_perf1_reg
        self.perf1_reg1 = next_perf1_reg1
        self.free_window = next_window
        self.free_head = next_head
        self.free_tail = next_tail
        self.free_count = next_count
        self.free_reserved = next_reserved
        self.cycle_count += 1

        return StepResult(
            expected=expected,
            need_enqueue=tuple(need_enqueue),
            accepted=tuple(accepted),
            alloc_slots=tuple(alloc_slots),
            fire_count=fire_count,
            nuke_count=nuke_count,
            freed_slots=tuple(sorted(freed)),
            query_nuke=tuple(query_nuke),
        )
