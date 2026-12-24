"""Real-snapshot functional-coverage observation for the MemCtrl formal groups.

The root environment already owns one :class:``MemCtrlMonitor`` that captures
all 153 exported pins on every rising edge and hands each immutable
:class:``MemCtrlSnapshot`` to exactly one consumer, which compares the fields
and samples coverage on the same snapshot.  This module is the coverage half of
that consumer for the eight transaction-snapshot groups other than
``memctrl.top_reg`` (top_reg keeps its registered-effect classifier in
``memctrl_env.py``).

Design rules
------------

* Every payload field is assembled from the *real* snapshot: the driven input
  pins (legal stimulus, already validated by the driver) and the exported
  result pins.  No signal is invented and no DUT output is ever turned into an
  expected value for the checker; result bins only classify what was observed.
* Derived transaction attributes (table occupancy, bundle ordering, update
  merge class, redirect survival, scrub progress) come from the input-only
  models in :mod:``env.model`` and from this observer's own input history.
  They never read a DUT output or an internal array.
* The observer never advances the clock, resets the DUT, injects a response or
  opens a second stepping path.  It runs inside the single monitor consumer.
* A coverage sample is a counting observation, not a field comparison and not
  a hardware PASS.  Bin hits are therefore never reported as functional
  evidence by this module.

Classification at a co-occurrence boundary
------------------------------------------

The formal samplers emit one sample covering every cover point of a group, so a
point that is not the active dimension of the current edge is recorded with an
explicit neutral class rather than a fabricated hit:

* ``ssit_read.read_stability`` -> ``not_rechecked`` until the same address is
  re-read with no intervening modelled update;
* ``ssit_strict.strict_result`` -> ``not_observed`` on an update edge with no
  result lane, and ``reset_clear`` -> ``not_applicable`` outside the reset
  window;
* ``reset_recovery.rebuild`` -> ``not_rebuilt`` at a phase boundary that did
  not observe a fresh update/allocation;
* ``lfst_redirect.clear_class`` -> ``none_cleared`` when the pointer matches no
  modelled item.

These neutral bins were added in the 7.2 coverage-point stage; they extend the
vocabulary without deleting a bin or lowering the reach goal (see
``coverage.py`` COVERAGE_POLICY).  The negative ``lfst_alloc.neg_control``
bins valid0/isstore0 are left for an explicit negative-control probe and are
not fabricated by sampling ordinary allocation edges.
"""

from __future__ import annotations

from typing import Any, Mapping, Optional, Sequence, Tuple

from suites.backend.ctrl.testbenches.mem_ctrl.coverage import sample_group_snapshot

from .model import LfstModel, SsitShadow, folded_pc_ssid, redirect_clears

#: Documented strict clear threshold: 14'h2000 clock edges after the last set.
STRICT_THRESHOLD_EDGES = 0x2000
#: Documented reset scrub window: 1024 edges after reset release.
SCRUB_EDGES = 0x400


class FormalCoverageObserver:
    """Consume same-edge snapshots and drive the eight transaction groups."""

    def __init__(self, groups: Mapping[str, Any]) -> None:
        self.groups = groups
        self.lfst = LfstModel()
        self.ssit = SsitShadow()
        #: Number of formal samples actually emitted.
        self.samples = 0
        #: Data-dependent skips (e.g. an out-of-vocabulary config).  A skip is
        #: never a pass: it only means this edge carried no honest class for a
        #: declared bin.
        self.skips = 0
        #: Bounded diagnostics for the execution stage; never raised here so a
        #: coverage-shape problem cannot mask a functional comparison.
        self.errors: list[str] = []
        #: Update pairs the independent document does not specify (both-miss,
        #: unequal folded ssid).  Their write is not modelled.
        self.ssit_model_gaps = 0

        self._reset_asserted = False
        self._release_edges = 0
        self._strict_edges = 0
        self._update_epoch = 0

        self._prev_ren = [0] * 8
        self._prev_raddr: list[Optional[int]] = [None] * 8
        self._prev_prev_ren = [0] * 8
        self._prev_update_valid = 0

        # raddr -> ((valid, ssid, strict), update_epoch of the observation)
        self._last_result: dict[int, Tuple[Tuple[int, int, int], int]] = {}

    # ------------------------------------------------------------------
    # Public entry
    # ------------------------------------------------------------------
    def observe(self, snapshot: Any) -> int:
        """Sample every applicable formal group on one real snapshot."""

        before = self.samples
        try:
            self._observe_one(snapshot)
        except Exception as error:  # coverage must not break a functional run
            self.errors.append("%s: %s" % (type(error).__name__, error))
        return self.samples - before

    def _observe_one(self, snapshot: Any) -> None:
        reset = snapshot.pin("reset")
        if reset is None:
            return
        if reset == 1:
            self._on_reset(snapshot)
            self._reset_tracking()
            return
        self._on_release_if_needed()

        csr = snapshot.csr()
        csr_bits = (
            csr.lvpred_disable,
            csr.storeset_wait_store,
            csr.no_spec_load,
        )
        update = snapshot.update()
        redirect = snapshot.redirect()
        dispatch = [snapshot.dispatch_req(lane) for lane in range(8)]
        response = [snapshot.dispatch_resp(lane) for lane in range(8)]
        reads = [snapshot.read_lane(lane) for lane in range(8)]
        ssit = [snapshot.ssit(lane) for lane in range(8)]
        stores = [snapshot.store(lane) for lane in range(2)]

        redirect_valid = redirect.valid == 1
        pointer = (
            redirect.sqidx.first_flag,
            redirect.sqidx.second_flag,
            redirect.sqidx.value,
        )
        pointer_defined = all(value is not None for value in pointer)

        # Classify every group on the pre-commit model state first, then apply
        # the documented clear-before-allocate ordering once.
        allocs = self._sample_dispatch(dispatch, response, csr_bits, redirect_valid)
        store_clears = self._sample_store_clear(stores)
        self._sample_redirect(redirect, dispatch, pointer, pointer_defined)
        self._sample_read_results(ssit, csr)
        self._sample_strict(snapshot, csr, update, ssit)
        self._sample_reset_window(snapshot, ssit)

        # Commit: redirect clear has priority over the same-edge allocation,
        # store clears settle next, then new allocations are written.
        if redirect_valid and pointer_defined:
            self.lfst.redirect(pointer)
        for ssid, item in store_clears:
            self.lfst.clear(ssid, item)
        for lane in allocs:
            request = dispatch[lane]
            self.lfst.allocate(
                request.ssid,
                (request.sqidx.first_flag, request.sqidx.second_flag,
                 request.sqidx.value),
            )

        if update.valid == 1:
            self._commit_update(update)

        # Rebuild observation after the scrub window.
        if self._release_edges > SCRUB_EDGES:
            if update.valid == 1:
                self._sample_rebuild("update_visible")
            if allocs:
                self._sample_rebuild("alloc_visible")

        self._advance_tracking(reads, update)

    # ------------------------------------------------------------------
    # Reset window
    # ------------------------------------------------------------------
    def _on_reset(self, snapshot: Any) -> None:
        if self._reset_asserted:
            return
        self._reset_asserted = True
        self._release_edges = 0
        self._strict_edges = 0
        self.lfst = LfstModel()
        self.ssit = SsitShadow()
        self._last_result.clear()
        self._emit(
            "memctrl.reset_recovery",
            {
                "phase": "asserted",
                "cleared_state": "lfst_empty",
                "scrub_addr": None,
                "rebuild": "not_rebuilt",
                "valid_treatment": "unscrubbed_not_judged",
            },
        )
        csr = snapshot.csr()
        timeout = self._timeout_config(csr.lvpred_timeout)
        if timeout is not None:
            self._emit(
                "memctrl.ssit_strict",
                {
                    "set_event": "different_ssid_no_set",
                    "threshold_phase": "before_threshold",
                    "timeout_config": timeout,
                    "strict_result": "not_observed",
                    "reset_clear": "reset_asserted",
                },
            )

    def _on_release_if_needed(self) -> None:
        if not self._reset_asserted:
            return
        self._reset_asserted = False
        self._release_edges = 0
        self._emit(
            "memctrl.reset_recovery",
            {
                "phase": "released_first",
                "cleared_state": "strict_zero",
                "scrub_addr": None,
                "rebuild": "not_rebuilt",
                "valid_treatment": "unscrubbed_not_judged",
            },
        )

    def _sample_reset_window(self, snapshot: Any, ssit: Sequence[Any]) -> None:
        if self._release_edges == SCRUB_EDGES:
            self._emit(
                "memctrl.reset_recovery",
                {
                    "phase": "scrub_complete_1024",
                    "cleared_state": "lfst_empty",
                    "scrub_addr": None,
                    "rebuild": "not_rebuilt",
                    "valid_treatment": "unscrubbed_not_judged",
                },
            )
        elif self._release_edges == SCRUB_EDGES + 1:
            self._emit(
                "memctrl.reset_recovery",
                {
                    "phase": "post_scrub_extra",
                    "cleared_state": "lfst_empty",
                    "scrub_addr": None,
                    "rebuild": "not_rebuilt",
                    "valid_treatment": "unscrubbed_not_judged",
                },
            )

        # The scrub order is internal; only a read result exposes a scrubbed
        # address.  Addresses below the modelled scrub frontier are treated as
        # scrubbed, the rest stay not-judged (R-UNINIT).
        if self._release_edges > SCRUB_EDGES + 1:
            return
        frontier = min(self._release_edges, SCRUB_EDGES)
        for lane in range(8):
            if self._prev_ren[lane] != 1:
                continue
            view = ssit[lane]
            raddr = self._prev_raddr[lane]
            if view.valid is None or raddr is None:
                continue
            if raddr < frontier:
                scrub_addr = raddr
                treatment = (
                    "scrubbed_known_zero" if view.valid == 0
                    else "unresolved_valid_one"
                )
            else:
                scrub_addr = None
                treatment = "unscrubbed_not_judged"
            cleared = "strict_zero" if view.strict == 0 else "lfst_empty"
            self._emit(
                "memctrl.reset_recovery",
                {
                    "phase": "post_scrub_extra",
                    "cleared_state": cleared,
                    "scrub_addr": scrub_addr,
                    "rebuild": "not_rebuilt",
                    "valid_treatment": treatment,
                },
            )

    def _sample_rebuild(self, kind: str) -> None:
        self._emit(
            "memctrl.reset_recovery",
            {
                "phase": "post_scrub_extra",
                "cleared_state": "lfst_empty",
                "scrub_addr": None,
                "rebuild": kind,
                "valid_treatment": "unscrubbed_not_judged",
            },
        )

    # ------------------------------------------------------------------
    # Dispatch: wait + allocation
    # ------------------------------------------------------------------
    def _sample_dispatch(
        self,
        dispatch: Sequence[Any],
        response: Sequence[Any],
        csr_bits: Sequence[Any],
        redirect_valid: bool,
    ) -> list[int]:
        allocs: list[int] = []
        if not all(value is not None for value in csr_bits):
            return allocs
        combo = "".join("1" if int(bit) else "0" for bit in csr_bits)
        known_combo = combo in ("000", "100", "010", "001", "110", "101")
        no_spec_load = int(csr_bits[2])

        pending_occupancy: dict[int, int] = {}

        for lane in range(8):
            request = dispatch[lane]
            resp = response[lane]
            if request.valid is None or request.isstore is None:
                continue
            if request.ssid is None:
                continue
            if resp.should_wait is None or resp.strict_should_wait is None:
                continue

            isstore_name = "store" if request.isstore == 1 else "load"

            # ---- dispatch_wait: legal requests plus the no_spec_load control
            if request.valid == 1 and known_combo:
                # A same-edge query observes the pre-write table; an earlier
                # same-bundle store is a distinct category, not an allocation.
                occupancy = self.lfst.valid_items(request.ssid)
                table_state = (
                    "empty" if occupancy == 0
                    else ("one_way" if occupancy == 1 else "two_way")
                )
                earlier = any(
                    dispatch[index].valid == 1
                    and dispatch[index].isstore == 1
                    and dispatch[index].ssid == request.ssid
                    for index in range(lane)
                )
                sqidx_source = (
                    "same_bundle_earlier" if earlier
                    else ("table_newest" if occupancy > 0 else "none")
                )
                self._emit(
                    "memctrl.dispatch_wait",
                    {
                        "table_state": table_state,
                        "same_bundle_store": "present" if earlier else "absent",
                        "config_bits": combo,
                        "config_isstore_cross": "%s_%s" % (combo, isstore_name),
                        "isstore": isstore_name,
                        "wait_result": (
                            "shouldwait_1" if resp.should_wait == 1 else "shouldwait_0"
                        ),
                        "strict_result": (
                            "strict_1" if resp.strict_should_wait == 1 else "strict_0"
                        ),
                        "sqidx_source": sqidx_source,
                        "ssid": request.ssid,
                    },
                )
            elif request.valid == 0 and no_spec_load == 1:
                occupancy = self.lfst.valid_items(request.ssid)
                table_state = (
                    "empty" if occupancy == 0
                    else ("one_way" if occupancy == 1 else "two_way")
                )
                self._emit(
                    "memctrl.dispatch_wait",
                    {
                        "table_state": table_state,
                        "same_bundle_store": "absent",
                        "config_bits": "valid0_no_spec_load1",
                        "config_isstore_cross": "valid0_no_spec_load1",
                        "isstore": isstore_name,
                        "wait_result": (
                            "shouldwait_1" if resp.should_wait == 1 else "shouldwait_0"
                        ),
                        "strict_result": (
                            "strict_1" if resp.strict_should_wait == 1 else "strict_0"
                        ),
                        "sqidx_source": "none",
                        "ssid": request.ssid,
                    },
                )

            # ---- lfst_alloc: only accepted store allocations are sampled so
            # the ssid_group obligation counts real allocations, not queries.
            if request.valid == 1 and request.isstore == 1:
                item = (
                    request.sqidx.first_flag,
                    request.sqidx.second_flag,
                    request.sqidx.value,
                )
                if any(value is None for value in item):
                    continue
                occupancy = pending_occupancy.get(
                    request.ssid, self.lfst.valid_items(request.ssid)
                )
                if occupancy == 0:
                    fill = "empty_to_one"
                elif occupancy == 1:
                    fill = "one_to_two"
                else:
                    fill = "full_overwrite"
                earlier = any(
                    dispatch[index].valid == 1
                    and dispatch[index].isstore == 1
                    and dispatch[index].ssid == request.ssid
                    for index in range(lane)
                )
                self._emit(
                    "memctrl.lfst_alloc",
                    {
                        "fill_transition": fill,
                        "ssid": request.ssid,
                        "neg_control": "not_a_negative",
                        "same_cycle": (
                            "redirect_clear_priority" if redirect_valid
                            else "no_redirect"
                        ),
                        "overwrite": (
                            "oldest_not_selected" if occupancy >= 2
                            else "no_overwrite"
                        ),
                        "write_pointer": (
                            "same_bundle_advanced" if earlier else "no_same_bundle"
                        ),
                    },
                )
                pending_occupancy[request.ssid] = occupancy + 1
                allocs.append(lane)

        return allocs

    # ------------------------------------------------------------------
    # Store clear
    # ------------------------------------------------------------------
    def _sample_store_clear(self, stores: Sequence[Any]) -> list[Tuple[int, Tuple]]:
        active = [lane for lane in range(2) if stores[lane].valid == 1]
        if not active:
            return []

        clears: list[Tuple[int, Tuple]] = []
        hits = 0
        misses = 0
        disabled = 0
        for lane in active:
            store = stores[lane]
            if store.ssid is None or store.store_set_hit is None:
                return []
            if store.store_set_hit == 0:
                disabled += 1
                continue
            item = (
                store.sqidx.first_flag,
                store.sqidx.second_flag,
                store.sqidx.value,
            )
            if any(value is None for value in item):
                return []
            if item in self.lfst.items(store.ssid):
                hits += 1
                clears.append((store.ssid, item))
            else:
                misses += 1

        if len(active) == 2 and hits == 2:
            clear_class = "dual_lane_hit"
        elif hits > 0:
            clear_class = "hit_selected"
        elif misses > 0:
            clear_class = "miss_sqidx"
        else:
            clear_class = "disabled_storeSetHit0"

        lane_class = "both" if len(active) == 2 else (
            "lane0" if active[0] == 0 else "lane1"
        )

        affected = {stores[lane].ssid for lane in active if stores[lane].ssid is not None}
        remaining_counts = {}
        for ssid in affected:
            removed = sum(1 for group, _ in clears if group == ssid)
            remaining_counts[ssid] = self.lfst.valid_items(ssid) - removed
        remaining = (
            "group_empty"
            if remaining_counts and all(count <= 0 for count in remaining_counts.values())
            else "other_way_visible"
        )
        target_effect = (
            "target_not_selected"
            if clears and all(count <= 0 for count in remaining_counts.values())
            else "unrelated_preserved"
        )
        self._emit(
            "memctrl.lfst_store_clear",
            {
                "clear_class": clear_class,
                "lane": lane_class,
                "remaining": remaining,
                "target_effect": target_effect,
            },
        )
        return clears

    # ------------------------------------------------------------------
    # Redirect
    # ------------------------------------------------------------------
    def _sample_redirect(
        self,
        redirect: Any,
        dispatch: Sequence[Any],
        pointer: Tuple[Any, Any, Any],
        pointer_defined: bool,
    ) -> None:
        if redirect.valid != 1 or not pointer_defined:
            return
        held = [
            (ssid, item)
            for ssid in range(64)
            for item in self.lfst.items(ssid)
        ]
        cleared = [
            (ssid, item)
            for ssid, item in held
            if all(value is not None for value in item)
            and redirect_clears(item, pointer)
        ]
        survivors = [entry for entry in held if entry not in cleared]

        if not cleared:
            clear_class = "none_cleared"
        elif any(item == pointer for _, item in cleared):
            clear_class = "pointer_equals"
        elif any(
            item[0] == pointer[0] and item[1:] >= pointer[1:]
            for _, item in cleared
        ):
            clear_class = "same_first_ge"
        elif any(item[0] != pointer[0] for _, item in cleared):
            clear_class = "cross_first_lt"
        elif all(entry in cleared for entry in held):
            clear_class = "clear_group_all"
        else:
            clear_class = "none_cleared"

        wrap = any(
            (item[2] == 0x3F and pointer[2] == 0x00)
            or (item[2] == 0x00 and pointer[2] == 0x3F)
            for _, item in cleared
        )
        if wrap:
            clear_class = "value_wrap"

        same_cycle_alloc = any(
            dispatch[lane].valid == 1 and dispatch[lane].isstore == 1
            for lane in range(8)
        )
        self._emit(
            "memctrl.lfst_redirect",
            {
                "clear_class": clear_class,
                "survivor": "older_retained" if survivors else "none_retained",
                "same_cycle_alloc": (
                    "redirect_and_alloc_priority" if same_cycle_alloc
                    else "redirect_only"
                ),
                "pointer_flags": "first%d_second%d" % (pointer[0], pointer[1]),
            },
        )

    # ------------------------------------------------------------------
    # SSIT read result / update / strict
    # ------------------------------------------------------------------
    def _sample_read_results(self, ssit: Sequence[Any], csr: Any) -> None:
        meta = []
        for lane in range(8):
            if self._prev_ren[lane] != 1:
                continue
            view = ssit[lane]
            if view.valid is None or view.ssid is None or view.strict is None:
                continue
            meta.append((lane, view, self._prev_raddr[lane]))
        if not meta:
            return

        alias = "unique"
        for first in range(len(meta)):
            for second in range(first + 1, len(meta)):
                left = meta[first]
                right = meta[second]
                if left[1].valid != 1 or right[1].valid != 1:
                    continue
                if left[1].ssid != right[1].ssid:
                    continue
                if (
                    left[2] is not None
                    and right[2] is not None
                    and left[2] != right[2]
                    and folded_pc_ssid(left[2]) == folded_pc_ssid(right[2])
                ):
                    alias = "alias_pc_same_ssid"
                elif alias == "unique":
                    alias = "same_ssid_other_lane"

        for lane, view, raddr in meta:
            if lane >= 2:
                preempt = "none"
            elif self._prev_update_valid == 1 and self._prev_ren[lane] == 1:
                if lane == 0:
                    preempt = "lane0_preempted"
                else:
                    preempt = (
                        "both_preempted" if self._prev_ren[0] == 1
                        else "lane1_preempted"
                    )
            else:
                preempt = "none"

            relation = (
                "consecutive_ren" if self._prev_prev_ren[lane] == 1
                else "first_ren"
            )
            result = (view.valid, view.ssid, view.strict)
            stability = "not_rechecked"
            if raddr is not None:
                previous = self._last_result.get(raddr)
                if previous is not None and previous[1] == self._update_epoch:
                    stability = (
                        "stable_after_read" if previous[0] == result
                        else "drifted_after_read"
                    )
                self._last_result[raddr] = (result, self._update_epoch)

            self._emit(
                "memctrl.ssit_read",
                {
                    "lane_index": lane,
                    "outcome": "hit" if view.valid == 1 else "miss",
                    "ren_relation": relation,
                    "preempt_class": preempt,
                    "alias_class": alias,
                    "read_stability": stability,
                },
            )

    def _sample_strict(
        self,
        snapshot: Any,
        csr: Any,
        update: Any,
        ssit: Sequence[Any],
    ) -> None:
        timeout = self._timeout_config(csr.lvpred_timeout)
        if timeout is None:
            return
        has_update = (
            update.valid == 1
            and update.ldpc is not None
            and update.stpc is not None
        )
        results = [
            ssit[lane]
            for lane in range(8)
            if self._prev_ren[lane] == 1
            and ssit[lane].strict is not None
        ]
        if not has_update and not results:
            return

        if has_update and folded_pc_ssid(update.ldpc) == folded_pc_ssid(update.stpc):
            set_event = "same_ssid_set"
        else:
            set_event = "different_ssid_no_set"

        if results:
            strict_result = (
                "strict_1" if any(view.strict == 1 for view in results)
                else "strict_0"
            )
            reset_clear = (
                "released_read" if self._release_edges <= SCRUB_EDGES + 1
                else "not_applicable"
            )
        else:
            strict_result = "not_observed"
            reset_clear = "not_applicable"

        self._emit(
            "memctrl.ssit_strict",
            {
                "set_event": set_event,
                "threshold_phase": self._threshold_phase(),
                "timeout_config": timeout,
                "strict_result": strict_result,
                "reset_clear": reset_clear,
            },
        )

    def _commit_update(self, update: Any) -> None:
        if update.ldpc is None or update.stpc is None:
            return
        try:
            self.ssit.update(update.ldpc, update.stpc)
        except ValueError:
            # The provided document does not define the both-miss tie-break for
            # unequal folded ssid; the write stays unmodelled and is counted.
            self.ssit_model_gaps += 1
            return
        self._update_epoch += 1
        if folded_pc_ssid(update.ldpc) == folded_pc_ssid(update.stpc):
            self._strict_edges = 0

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _timeout_config(value: Any) -> Optional[str]:
        if value is None:
            return None
        if value == 0:
            return "timeout_0"
        if value == 1:
            return "timeout_1"
        return "timeout_other"

    def _threshold_phase(self) -> str:
        if self._strict_edges < STRICT_THRESHOLD_EDGES:
            return "before_threshold"
        if self._strict_edges == STRICT_THRESHOLD_EDGES:
            return "at_threshold_clear"
        return "after_threshold"

    def _advance_tracking(
        self, reads: Sequence[Any], update: Any
    ) -> None:
        self._prev_prev_ren = list(self._prev_ren)
        self._prev_ren = [
            1 if reads[lane].ren == 1 else 0 for lane in range(8)
        ]
        self._prev_raddr = [reads[lane].raddr for lane in range(8)]
        self._prev_update_valid = 1 if update.valid == 1 else 0

        if self._strict_edges <= STRICT_THRESHOLD_EDGES + 1:
            self._strict_edges += 1
        else:
            self._strict_edges = 0
        self._release_edges += 1

    def _reset_tracking(self) -> None:
        self._prev_prev_ren = [0] * 8
        self._prev_ren = [0] * 8
        self._prev_raddr = [None] * 8
        self._prev_update_valid = 0

    def _emit(self, name: str, payload: Mapping[str, Any]) -> None:
        try:
            sample_group_snapshot(name, self.groups[name], payload)
            self.samples += 1
        except Exception as error:  # keep the single consumer alive
            self.skips += 1
            if len(self.errors) < 32:
                self.errors.append(
                    "%s payload %r: %s: %s"
                    % (name, dict(payload), type(error).__name__, error)
                )


__all__ = ["FormalCoverageObserver", "SCRUB_EDGES", "STRICT_THRESHOLD_EDGES"]
