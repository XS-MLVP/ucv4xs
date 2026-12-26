"""Transaction-path functional coverage sampler for MissTrack.

The sampler consumes the same immutable rising-edge snapshot that the checker
just compared.  Every sample call is made only after the independent model
comparison passed (checked=True), and all attributes are derived from the
accepted input history, the pre-edge model state and the observed io_spec
tuple.  No DUT internal signal is read.
"""

from __future__ import annotations

from typing import Any

from coverage import MissTrackCoverage
from transactions import (
    ENTRIES,
    LANES,
    dcache_idx,
    popcount,
    source_vline,
    way_index,
)


def _classify_segment(prev: int | None, cur: int) -> int:
    """Classify which vaddr segment changed between two accepted addresses.

    0=[5:0] block offset, 1=[11:6] idx low, 2=[47:12] XOR-folded bits,
    3=[49:6] full virtual-line identity (including first observation or a
    change only in the top [49:48] bits).
    """
    if prev is None:
        return 3
    if (prev & 0x3F) != (cur & 0x3F):
        return 0
    if ((prev >> 6) & 0x3F) != ((cur >> 6) & 0x3F):
        return 1
    if ((prev >> 12) & ((1 << 36) - 1)) != ((cur >> 12) & ((1 << 36) - 1)):
        return 2
    return 3


def _overlaps(idx: int, way_mask: int, inv: tuple[bool, int, int] | None) -> bool:
    if inv is None or not inv[0]:
        return False
    return inv[1] == idx and (inv[2] & way_mask) != 0


class CoverageSampler:
    """Build and sample the five formal coverage groups after each check."""

    def __init__(self) -> None:
        self.model = MissTrackCoverage()
        self._prev_query_vaddr: list[int | None] = [None] * LANES
        self._prev_event_vaddr: dict[str, int | None] = {
            "install": None,
            "s2_0": None,
            "s2_1": None,
            "s2_2": None,
        }
        self._post_reset = False
        self._released_query_pending = False
        self._released_install_pending = False
        self._retain_pending = False
        self._retained_last_grant: int | None = None

    # -- public -----------------------------------------------------------
    def groups(self):
        return self.model.groups()

    def note_reset_edge(self, pre_state) -> None:
        """Record a clocked reset edge and the known lastGrant before it."""
        self._post_reset = True
        self._released_query_pending = True
        self._released_install_pending = True
        if pre_state is not None:
            self._retained_last_grant = pre_state.last_grant
            self._retain_pending = True
        else:
            self._retained_last_grant = None
            self._retain_pending = False

    def note_async_reset(self, pre_states) -> None:
        """Record an asynchronous reset assertion without a clock edge."""
        self._post_reset = True
        self._released_query_pending = True
        self._released_install_pending = True
        if pre_states is not None and len(pre_states) == 1:
            self._retained_last_grant = pre_states[0].last_grant
            self._retain_pending = True
        else:
            self._retained_last_grant = None
            self._retain_pending = False

    def sample_async_reset(self, snapshot, pre_states) -> None:
        """Sample the async reset assertion observation (checked by env)."""
        self.note_async_reset(pre_states)
        self.model.sample_interface(
            checked=True,
            way=4,
            lane=3,
            addr_segment=3,
            io_spec=1 if any(snapshot.spec) else 0,
        )
        self.model.sample_lifecycle(
            checked=True,
            invalidate_way=4,
            suppress_window=3,
            clear_case=4,
            reset_case=0,
            lifecycle_outcome=0,
        )
        self.model.sample_table(
            checked=True,
            refresh_action=2,
            insert_action=2,
            arbiter_initial=2,
            victim_rule=3,
            last_grant=(
                4
                if pre_states is None or len(pre_states) != 1
                else pre_states[0].last_grant
            ),
            grant_set=3,
            grant_winner=4,
        )

    # -- per-cycle sampling ----------------------------------------------
    def sample_cycle(self, trace: dict[str, Any]) -> None:
        snapshot = trace["snapshot"]
        inputs = trace["inputs"]
        spec = snapshot.spec
        pre_states = trace["pre_states"]
        pre_state = trace["pre_state"]
        steps = trace["steps"]
        settled = trace["settled_info"]
        history_s0_valid = trace["history_s0_valid"]
        would_be_spec = trace["would_be_spec"]
        step = steps[0] if steps else None

        # Reset edge bookkeeping happens before the released-cycle sampling.
        if inputs.reset:
            self.note_reset_edge(pre_state)

        self._sample_query(trace, settled, history_s0_valid, spec, inputs)
        self._sample_interface(trace, pre_state, settled, spec, inputs)
        self._sample_events(trace, pre_state, step, inputs)
        self._sample_table(trace, pre_states, pre_state, steps, step, inputs)
        self._sample_lifecycle(
            trace,
            pre_state,
            steps,
            step,
            inputs,
            spec,
            would_be_spec,
        )

    # -- query ------------------------------------------------------------
    def _sample_query(self, trace, settled, history_s0_valid, spec, inputs) -> None:
        prev_valid = history_s0_valid[-1] if history_s0_valid else (0, 0, 0)
        prevprev_valid = history_s0_valid[-2] if len(history_s0_valid) >= 2 else (0, 0, 0)

        for lane in range(LANES):
            info = settled.get(lane)
            if info is not None:
                match_count = info.get("match_count")
                if match_count is None:
                    continue
                mc = 2 if match_count >= 2 else int(match_count)
                self.model.sample_query(
                    checked=True,
                    match_count=mc,
                    response=spec[lane],
                    clear_next=inputs.clear,
                    multi_match=1 if match_count >= 2 else 0,
                    bubble=0,
                    recovery=(
                        1
                        if info.get("prev_s0_valid") == 0
                        and info.get("prev2_s0_valid") == 1
                        else 0
                    ),
                    lane=lane,
                )
            elif prev_valid[lane] == 0 and prevprev_valid[lane] == 1:
                self.model.sample_query(
                    checked=True,
                    match_count=3,
                    response=spec[lane],
                    clear_next=inputs.clear,
                    multi_match=0,
                    bubble=1,
                    recovery=0,
                    lane=lane,
                )

    # -- interface --------------------------------------------------------
    def _sample_interface(self, trace, pre_state, settled, spec, inputs) -> None:
        active = (
            any(inputs.s0_valid)
            or any(inputs.s2_valid)
            or bool(inputs.install_valid)
            or bool(inputs.invalidate_valid)
            or bool(inputs.clear)
            or bool(inputs.reset)
            or bool(settled)
        )
        if not active:
            return

        # Lane: accepted s0 first, then settled response, then s2 lane.
        if any(inputs.s0_valid):
            lane = next(i for i in range(LANES) if inputs.s0_valid[i])
        elif settled:
            lane = min(settled)
        elif any(inputs.s2_valid):
            lane = next(i for i in range(LANES) if inputs.s2_valid[i])
        else:
            lane = 3  # no_lane

        # Way: one-hot install, then one-hot s2, then unique matched entry.
        way = 4
        if inputs.install_valid and popcount(inputs.install_way) == 1:
            way = way_index(inputs.install_way)
        else:
            for l in range(LANES):
                if inputs.s2_valid[l] and popcount(inputs.s2_way[l]) == 1:
                    way = way_index(inputs.s2_way[l])
                    break
            if way == 4 and settled and pre_state is not None:
                for info in settled.values():
                    if info is None or info.get("match_count") != 1:
                        continue
                    line = source_vline(info["vaddr"])
                    for entry in pre_state.entries:
                        if entry.valid and entry.src_vline == line:
                            way = entry.way_index
                            break
                    if way != 4:
                        break

        # Address segment: first settled query transition, else event vaddr.
        seg = 3
        if settled:
            lane_q = min(settled)
            info = settled[lane_q]
            if info is not None:
                vaddr = info["vaddr"]
                seg = _classify_segment(self._prev_query_vaddr[lane_q], vaddr)
                self._prev_query_vaddr[lane_q] = vaddr
        elif inputs.install_valid and popcount(inputs.install_way) == 1:
            vaddr = inputs.install_vaddr
            seg = _classify_segment(self._prev_event_vaddr["install"], vaddr)
            self._prev_event_vaddr["install"] = vaddr
        else:
            for l in range(LANES):
                if inputs.s2_valid[l] and popcount(inputs.s2_way[l]) == 1:
                    key = f"s2_{l}"
                    vaddr = inputs.s2_vaddr[l]
                    seg = _classify_segment(self._prev_event_vaddr[key], vaddr)
                    self._prev_event_vaddr[key] = vaddr
                    break

        io_spec = spec[lane] if lane < LANES else (1 if any(spec) else 0)
        self.model.sample_interface(
            checked=True,
            way=way,
            lane=lane,
            addr_segment=seg,
            io_spec=io_spec,
        )

    # -- events -----------------------------------------------------------
    def _sample_events(self, trace, pre_state, step, inputs) -> None:
        if pre_state is None or step is None:
            return
        inv_cur = (
            bool(inputs.invalidate_valid),
            inputs.invalidate_idx,
            inputs.invalidate_way,
        )
        prev_inv = (
            bool(pre_state.previous_invalidate.valid),
            pre_state.previous_invalidate.idx,
            pre_state.previous_invalidate.way,
        )

        raw_valid = step.raw_event_valid
        canonical = step.canonical_valid

        # Same-slot priority / distinct / single classification for this cycle.
        raw_slots: dict[int, tuple[int, int]] = {}
        if inputs.install_valid and popcount(inputs.install_way) == 1:
            raw_slots[0] = (dcache_idx(inputs.install_vaddr), way_index(inputs.install_way))
        for lane in range(LANES):
            if inputs.s2_valid[lane] and popcount(inputs.s2_way[lane]) == 1:
                raw_slots[1 + lane] = (
                    dcache_idx(inputs.s2_vaddr[lane]),
                    way_index(inputs.s2_way[lane]),
                )
        active_raw = [j for j in range(4) if raw_valid[j] and j in raw_slots]
        slot_groups: dict[tuple[int, int], list[int]] = {}
        for j in active_raw:
            slot_groups.setdefault(raw_slots[j], []).append(j)
        multi_groups = [sorted(js) for js in slot_groups.values() if len(js) > 1]
        if multi_groups:
            winner_ch = min(g[0] for g in multi_groups)
            priority_winner = winner_ch if winner_ch <= 2 else 2
        elif len(active_raw) >= 2:
            priority_winner = 3  # distinct_slots
        elif len(active_raw) == 1:
            priority_winner = 4  # single_event
        else:
            priority_winner = 5  # no_event

        # Install candidate channel.
        if inputs.install_valid:
            pc = popcount(inputs.install_way)
            if pc == 0:
                way_class = 2
                install_filter = 3
            elif pc > 1:
                way_class = 1
                install_filter = 3
            else:
                way_class = 0
                idx = dcache_idx(inputs.install_vaddr)
                if inputs.clear:
                    install_filter = 2
                elif _overlaps(idx, inputs.install_way, inv_cur):
                    install_filter = 1
                else:
                    install_filter = 0
            if raw_valid[0] and canonical[0] and not inputs.clear:
                merge_effect = 0
            elif raw_valid[0] and not canonical[0]:
                merge_effect = 1
            else:
                merge_effect = 2
            self.model.sample_events(
                checked=True,
                install_filter=install_filter,
                install_way_class=way_class,
                train_filter=5,
                source=0,
                priority_winner=priority_winner,
                merge_effect=merge_effect,
            )

        # s2 training candidate channels.
        for lane in range(LANES):
            if not inputs.s2_valid[lane]:
                continue
            way = inputs.s2_way[lane]
            pc = popcount(way)
            if pc != 1:
                train_filter = 4
            elif pre_state.previous_clear:
                train_filter = 1
            else:
                idx = dcache_idx(inputs.s2_vaddr[lane])
                if _overlaps(idx, way, inv_cur):
                    train_filter = 2
                elif _overlaps(idx, way, prev_inv):
                    train_filter = 3
                elif inputs.clear:
                    train_filter = 6
                else:
                    train_filter = 0
            j = 1 + lane
            if raw_valid[j] and canonical[j] and not inputs.clear:
                merge_effect = 0
            elif raw_valid[j] and not canonical[j]:
                merge_effect = 1
            else:
                merge_effect = 2
            self.model.sample_events(
                checked=True,
                install_filter=4,
                install_way_class=3,
                train_filter=train_filter,
                source=j,
                priority_winner=priority_winner,
                merge_effect=merge_effect,
            )

    # -- table ------------------------------------------------------------
    def _sample_table(self, trace, pre_states, pre_state, steps, step, inputs) -> None:
        requests: tuple[int, ...] = ()
        refreshed: tuple[int, ...] = ()
        invalidated: tuple[int, ...] = ()
        if steps:
            # Requests are identical across open states for a given input.
            request_sets = {s.insert_requests for s in steps}
            if len(request_sets) == 1:
                requests = steps[0].insert_requests
            winners = {s.winner_channel for s in steps}
            winner = steps[0].winner_channel if len(winners) == 1 else None
            refreshed = steps[0].refreshed_entries
            invalidated = steps[0].invalidated_entries
            victim = steps[0].victim if len({s.victim for s in steps}) == 1 else None
        else:
            winner = None
            victim = None

        if refreshed:
            refresh_action = 1 if inputs.invalidate_valid else 0
        else:
            refresh_action = 2

        if winner is not None:
            insert_action = 0
        elif len(requests) > 1:
            insert_action = 1
        elif requests:
            insert_action = 0
        else:
            insert_action = 2

        if requests:
            arbiter_initial = 0 if len(pre_states) == 1 else 1
        else:
            arbiter_initial = 2

        victim_rule = 5
        if inputs.reset or inputs.clear:
            victim_rule = 3
        elif winner is not None and victim is not None and pre_state is not None:
            maintained_valid = [
                entry.valid and i not in invalidated
                for i, entry in enumerate(pre_state.entries)
            ]
            if any(not v for v in maintained_valid):
                victim_rule = 0
            elif victim == ENTRIES - 1 and pre_state.next_victim == ENTRIES - 1:
                victim_rule = 2
            else:
                victim_rule = 1
        elif refreshed:
            victim_rule = 4

        if pre_state is not None:
            last_grant = pre_state.last_grant
        else:
            last_grant = 4

        if not requests:
            grant_set = 3
        elif len(requests) == 1:
            grant_set = 0
        elif len(requests) == 4:
            grant_set = 2
        else:
            grant_set = 1

        if winner is not None:
            grant_winner = winner
        elif requests:
            grant_winner = 5
        else:
            grant_winner = 4

        self.model.sample_table(
            checked=True,
            refresh_action=refresh_action,
            insert_action=insert_action,
            arbiter_initial=arbiter_initial,
            victim_rule=victim_rule,
            last_grant=last_grant,
            grant_set=grant_set,
            grant_winner=grant_winner,
        )

    # -- lifecycle --------------------------------------------------------
    def _sample_lifecycle(
        self, trace, pre_state, steps, step, inputs, spec, would_be_spec
    ) -> None:
        inv_cur = (
            bool(inputs.invalidate_valid),
            inputs.invalidate_idx,
            inputs.invalidate_way,
        )

        if inputs.invalidate_valid:
            invalidated = step.invalidated_entries if step is not None else ()
            if invalidated:
                invalidate_way = (
                    1 if popcount(inputs.invalidate_way) > 1 else 0
                )
            elif pre_state is not None:
                same_idx = any(
                    e.valid and e.idx == inputs.invalidate_idx
                    for e in pre_state.entries
                )
                invalidate_way = 3 if same_idx else 2
            else:
                invalidate_way = 2
        else:
            invalidate_way = 4

        if any(inputs.s2_valid):
            cur_supp = False
            prev_supp = False
            if pre_state is not None:
                prev_inv = (
                    bool(pre_state.previous_invalidate.valid),
                    pre_state.previous_invalidate.idx,
                    pre_state.previous_invalidate.way,
                )
                for lane in range(LANES):
                    if not inputs.s2_valid[lane]:
                        continue
                    way = inputs.s2_way[lane]
                    if popcount(way) != 1:
                        continue
                    idx = dcache_idx(inputs.s2_vaddr[lane])
                    if _overlaps(idx, way, inv_cur):
                        cur_supp = True
                    elif _overlaps(idx, way, prev_inv):
                        prev_supp = True
            suppress_window = 1 if cur_supp else (2 if prev_supp else 0)
        else:
            suppress_window = 3

        if inputs.clear:
            if pre_state is not None and pre_state.previous_clear:
                clear_case = 1
            elif any(inputs.s0_valid):
                clear_case = 2
            elif any(inputs.s2_valid) or inputs.install_valid:
                clear_case = 3
            else:
                clear_case = 0
        else:
            clear_case = 4

        reset_case = 4
        if not inputs.reset:
            if any(inputs.s0_valid) and self._released_query_pending:
                reset_case = 1
                self._released_query_pending = False
            elif (
                self._retain_pending
                and step is not None
                and len(step.insert_requests) > 1
                and pre_state is not None
                and pre_state.last_grant == self._retained_last_grant
            ):
                reset_case = 3
                self._retain_pending = False
            elif inputs.install_valid and self._released_install_pending:
                reset_case = 2
                self._released_install_pending = False

        if inputs.reset:
            lifecycle_outcome = 0
        elif inputs.clear and would_be_spec is not None and any(would_be_spec):
            lifecycle_outcome = 3
        elif inputs.clear:
            lifecycle_outcome = 0
        elif step is not None and step.invalidated_entries:
            lifecycle_outcome = 1
        elif inputs.invalidate_valid:
            lifecycle_outcome = 2
        elif any(spec):
            lifecycle_outcome = 4
        else:
            lifecycle_outcome = 5

        self.model.sample_lifecycle(
            checked=True,
            invalidate_way=invalidate_way,
            suppress_window=suppress_window,
            clear_case=clear_case,
            reset_case=reset_case,
            lifecycle_outcome=lifecycle_outcome,
        )
