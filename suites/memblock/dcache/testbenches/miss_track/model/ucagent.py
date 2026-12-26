"""Independent reference model for the current MissTrack RTL interface.

The model is a software state machine written from the design requirements and
the observed port-level rules documented in ut_project/docs/spec/design/MissTrack.md.
It never reads DUT internal state or DUT outputs to form expected values.

Sampling convention: one env cycle drives request inputs at the falling edge and
samples the DUT's public io_spec outputs at the following rising edge (setup
value before that edge updates registers). An S0 query captured at edge t is
therefore observed in the next cycle's sample, matching the documented S0->S1
register timing.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Tuple

from suites.memblock.dcache.testbenches.miss_track.transactions.ucagent import CycleRequest


ENTRIES = 16
SRC_VLINE_BITS = 44
UNTAG_BITS = 6


def index_of(vaddr: int) -> int:
    """8-bit table index: {XOR of vaddr[47:12] 2-bit pairs, vaddr[11:6]}."""
    hi = 0
    for bit in range(12, 48, 2):
        hi ^= (vaddr >> bit) & 0x3
    low = (vaddr >> 6) & 0x3F
    return ((hi & 0x3) << 6) | low


def way_is_single(way: int) -> bool:
    return way.bit_count() == 1


def way_index_of(way: int) -> int:
    """Map single-bit 4-bit way mask to 2-bit encoded way index."""
    if not way_is_single(way):
        raise ValueError(f"multi/zero way {way:#x} has no encoded way_index")
    if way & 0x1:
        return 0
    if way & 0x2:
        return 1
    if way & 0x4:
        return 2
    if way & 0x8:
        return 3
    raise AssertionError("unreachable")


def src_vline_of(vaddr: int) -> int:
    return (vaddr >> UNTAG_BITS) & ((1 << SRC_VLINE_BITS) - 1)


@dataclass
class Entry:
    valid: bool = False
    idx: int = 0
    src_vline: int = 0
    way_index: int = 0


@dataclass
class InvalidateState:
    valid: bool = False
    idx: int = 0
    way: int = 0


@dataclass
class Event:
    valid: bool = False
    idx: int = 0
    way_index: int = 0
    src_vline: int = 0


@dataclass
class CycleInfo:
    """Diagnostic metadata for coverage and debugging (not DUT inputs)."""

    pre_entries: List[Tuple[bool, int, int, int]]
    observed_sampled: List[int] = field(default_factory=lambda: [0, 0, 0])
    observed_pre_has_entry: List[bool] = field(default_factory=lambda: [False, False, False])
    query_kinds: List[str] = field(default_factory=lambda: ["bubble", "bubble", "bubble"])
    s0_match_counts: List[int] = field(default_factory=lambda: [0, 0, 0])
    events: List[Event] = field(default_factory=list)
    canonical: List[bool] = field(default_factory=lambda: [False, False, False, False])
    shadowed: List[bool] = field(default_factory=lambda: [False, False, False, False])
    matched_existing: List[bool] = field(default_factory=lambda: [False, False, False, False])
    candidate_indices: List[int] = field(default_factory=list)
    chosen: int | None = None
    victim: int | None = None
    inserted: bool = False
    full_victim: bool = False
    ptr_reset_pending_before: bool = False
    invalidate_hit_count: int = 0
    clear_no_insert: bool = False
    suppressed_by_previous_clear: bool = False
    suppressed_by_current_invalidate: bool = False
    suppressed_by_previous_invalidate: bool = False
    install_suppressed_by_invalidate: bool = False
    multi_way_install: bool = False
    multi_way_train_lanes: List[int] = field(default_factory=list)
    effective_single_way_events: List[Tuple[int, int]] = field(default_factory=list)
    event_keys: List[Tuple[int, int]] = field(default_factory=list)


class MissTrackModel:
    """Cycle-accurate software model of expected observable behavior."""

    def __init__(self) -> None:
        self.entries: List[Entry] = [Entry() for _ in range(ENTRIES)]
        self.previous_invalidate = InvalidateState()
        self.previous_clear = False
        self.s1_resident = [0, 0, 0]
        self.s1_sampled = [0, 0, 0]
        self.s1_kind = ["bubble", "bubble", "bubble"]
        self.s1_pre_has_entry = [False, False, False]
        self.next_victim = 0
        self.last_grant = 0
        self.ptr_reset_pending = False
        self.cycles = 0

    def reset_state(self) -> None:
        """Apply the synchronous reset values of MissTrack (not RRArbiter lastGrant)."""
        self.entries = [Entry() for _ in range(ENTRIES)]
        self.previous_invalidate = InvalidateState()
        self.previous_clear = False
        self.s1_resident = [0, 0, 0]
        self.s1_sampled = [0, 0, 0]
        self.s1_kind = ["bubble", "bubble", "bubble"]
        self.s1_pre_has_entry = [False, False, False]
        self.next_victim = 0
        self.ptr_reset_pending = False
        self.cycles = 0
        # last_grant intentionally preserved: RRArbiter4 has no reset input.

    def snapshot(self) -> List[Tuple[bool, int, int, int]]:
        return [(e.valid, e.idx, e.src_vline, e.way_index) for e in self.entries]

    def _make_event(self, valid: bool, vaddr: int, way: int) -> Event:
        idx = index_of(vaddr)
        wi = way_index_of(way) if way_is_single(way) else 0
        return Event(valid=valid, idx=idx, way_index=wi, src_vline=src_vline_of(vaddr))

    def step(self, request: CycleRequest) -> Tuple[Tuple[int, int, int], CycleInfo]:
        """Observe pre-edge outputs, advance one clock edge, return expected output."""
        info = CycleInfo(pre_entries=self.snapshot())
        info.observed_sampled = list(self.s1_sampled)
        info.observed_pre_has_entry = list(self.s1_pre_has_entry)
        info.query_kinds = list(self.s1_kind)
        old_entries = [Entry(e.valid, e.idx, e.src_vline, e.way_index) for e in self.entries]
        inv = request.invalidate
        clear = request.clear

        # A) Output during this cycle is from the S1 registers captured last edge,
        #    gated combinationally by the current io_clear input.
        expected = tuple(
            int((not self.s1_resident[lane]) and self.s1_sampled[lane] and not clear)
            for lane in range(3)
        )

        # B) Capture new S0 query state at this rising edge using the pre-edge table.
        new_s1_resident = [0, 0, 0]
        new_s1_sampled = [0, 0, 0]
        new_s1_kind = ["bubble", "bubble", "bubble"]
        new_s1_pre_has_entry = [False, False, False]
        any_valid_pre = any(e.valid for e in old_entries)
        for lane_idx, lane in enumerate(request.lanes):
            matches = sum(
                1 for e in old_entries
                if e.valid and e.src_vline == src_vline_of(lane.s0_vaddr)
            )
            info.s0_match_counts[lane_idx] = matches
            new_s1_resident[lane_idx] = int(matches == 1 and not clear)
            new_s1_sampled[lane_idx] = int(lane.s0_valid)
            new_s1_pre_has_entry[lane_idx] = any_valid_pre
            if not lane.s0_valid:
                new_s1_kind[lane_idx] = "bubble"
            elif clear:
                new_s1_kind[lane_idx] = "clear"
            elif matches == 0:
                new_s1_kind[lane_idx] = "miss"
            elif matches == 1:
                new_s1_kind[lane_idx] = "unique"
            else:
                new_s1_kind[lane_idx] = "multi"

        # C) Events: event 0 install, events 1..3 loads_0..2 S2 training.
        inst = request.install
        inst_single = inst.valid and way_is_single(inst.way)
        inst_idx = index_of(inst.vaddr)
        inst_suppressed = bool(
            inst_single and inv.valid and inv.idx == inst_idx
            and (inv.way & inst.way) != 0
        )
        info.install_suppressed_by_invalidate = inst_suppressed
        info.multi_way_install = bool(inst.valid and not way_is_single(inst.way))
        events = [self._make_event(bool(inst_single and not inst_suppressed), inst.vaddr, inst.way)]

        for lane_idx, lane in enumerate(request.lanes):
            single = lane.s2_valid and way_is_single(lane.s2_way)
            if lane.s2_valid and not way_is_single(lane.s2_way):
                info.multi_way_train_lanes.append(lane_idx)
            idx = index_of(lane.s2_vaddr)
            suppressed_prev_clear = bool(single and self.previous_clear)
            suppressed_cur_inv = bool(
                single and inv.valid and inv.idx == idx and (inv.way & lane.s2_way) != 0
            )
            suppressed_prev_inv = bool(
                single and self.previous_invalidate.valid
                and self.previous_invalidate.idx == idx
                and (self.previous_invalidate.way & lane.s2_way) != 0
            )
            if suppressed_prev_clear:
                info.suppressed_by_previous_clear = True
            if suppressed_cur_inv:
                info.suppressed_by_current_invalidate = True
            if suppressed_prev_inv:
                info.suppressed_by_previous_invalidate = True
            valid = bool(
                single and not suppressed_prev_clear
                and not suppressed_cur_inv and not suppressed_prev_inv
            )
            events.append(self._make_event(valid, lane.s2_vaddr, lane.s2_way))
        info.events = events

        canonical: List[bool] = []
        shadowed: List[bool] = []
        for j, ev in enumerate(events):
            is_shadowed = any(
                events[k].valid and events[k].idx == ev.idx
                and events[k].way_index == ev.way_index
                for k in range(j)
            )
            shadowed.append(is_shadowed)
            canonical.append(bool(ev.valid and not is_shadowed))
        info.canonical = canonical
        info.shadowed = shadowed
        info.event_keys = [(ev.idx, ev.way_index) for ev in events]
        for j, ev in enumerate(events):
            if canonical[j]:
                info.effective_single_way_events.append((j, ev.src_vline))

        # D) Maintained valid entries after invalidate (clear handled at commit).
        maintained_valid: List[bool] = []
        invalidate_hits = 0
        for e in old_entries:
            hit = bool(
                e.valid and inv.valid and inv.idx == e.idx
                and (inv.way & (1 << e.way_index)) != 0
            )
            if hit:
                invalidate_hits += 1
            maintained_valid.append(bool(e.valid and not hit))
        info.invalidate_hit_count = invalidate_hits

        new_entries = [
            Entry(e.valid, e.idx, e.src_vline, e.way_index) for e in old_entries
        ]
        for i in range(ENTRIES):
            new_entries[i].valid = maintained_valid[i]

        # E) Update matching existing entries in place (canonical earliest event wins).
        for i in range(ENTRIES):
            if not old_entries[i].valid:
                continue
            matching = [
                j for j in range(4)
                if canonical[j]
                and old_entries[i].idx == events[j].idx
                and old_entries[i].way_index == events[j].way_index
            ]
            if matching:
                winner = events[matching[0]]
                new_entries[i].src_vline = winner.src_vline
                info.matched_existing[matching[0]] = True

        # F) Candidates for the single insertion port.
        candidates: List[int] = []
        for j in range(4):
            if not canonical[j]:
                continue
            matched = any(
                old_entries[i].valid
                and old_entries[i].idx == events[j].idx
                and old_entries[i].way_index == events[j].way_index
                for i in range(ENTRIES)
            )
            info.matched_existing[j] = info.matched_existing[j] or matched
            if not matched:
                candidates.append(j)
        info.candidate_indices = candidates

        chosen: int | None = None
        victim: int | None = None
        full_victim = False
        info.ptr_reset_pending_before = self.ptr_reset_pending
        if clear:
            info.clear_no_insert = bool(candidates)
        elif candidates:
            order = [(self.last_grant + 1 + k) % 4 for k in range(4)]
            chosen = next(j for j in order if j in candidates)
            if not all(maintained_valid):
                victim = next(i for i in range(ENTRIES) if not maintained_valid[i])
            else:
                victim = self.next_victim
                full_victim = True
            new_entries[victim] = Entry(
                valid=True,
                idx=events[chosen].idx,
                src_vline=events[chosen].src_vline,
                way_index=events[chosen].way_index,
            )
            self.next_victim = (victim + 1) % ENTRIES
            self.last_grant = chosen
            info.inserted = True
            info.full_victim = full_victim
            if full_victim and self.ptr_reset_pending:
                self.ptr_reset_pending = False
        info.chosen = chosen
        info.victim = victim

        if clear:
            for e in new_entries:
                e.valid = False
            self.next_victim = 0
            self.ptr_reset_pending = True

        # G) Commit state for the next cycle.
        self.entries = new_entries
        self.previous_clear = clear
        self.previous_invalidate = InvalidateState(inv.valid, inv.idx, inv.way)
        self.s1_resident = new_s1_resident
        self.s1_sampled = new_s1_sampled
        self.s1_kind = new_s1_kind
        self.s1_pre_has_entry = new_s1_pre_has_entry
        self.cycles += 1
        return expected, info
