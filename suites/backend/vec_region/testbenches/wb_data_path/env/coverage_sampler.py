"""Formal/auxiliary coverage sampling from the single monitor snapshot.

The coverage model in :mod:`coverage` is transaction based: each cover point is
expressed over derived integer codes and the environment feeds one immutable
snapshot via ``sample_transaction``.  The formal groups are instantiated with
``instantiate_formal`` (capture=True) and the open/input-assumption groups with
``instantiate_aux`` (capture=False) so self-checks never enter the formal
functional-coverage goal.

``Execution(coverage=[...])`` / ``build_execution`` are intentionally not used:
those require signal-bound groups, while this DUT's cover points are derived
transaction codes.  The documented transaction path is followed instead: one
monitor snapshot is used for both the checker and these samples.
"""

import suites.backend.vec_region.testbenches.wb_data_path.coverage as coverage_model
from suites.backend.vec_region.testbenches.wb_data_path.coverage import (  # noqa: F401  (re-exported for discoverability)
    AUX_GROUPS,
    FORMAL_GROUPS,
    instantiate_aux,
    instantiate_formal,
    sample_transaction,
)

from .bundle import LANES
from .model import CycleExpectation
from .transactions import requests_from_snapshot

MASK128 = (1 << 128) - 1
ALT_A = int("10" * 64, 2)
ALT_B = int("01" * 64, 2)

# Functional-coverage aggregation
# --------------------------------
# A RunToffee full run executes many tests, each building its own environment.
# If every environment instantiated its own groups (the old
# ``WbDataPath.e<N>.<group>`` naming), the report contained one partial copy of
# each group per test and no group ever reached its goal even though the run as
# a whole hit every bin.  The formal groups are therefore instantiated once per
# process under a stable name and shared by all environments; each environment
# still owns its own *history* state (previous wen, idle span, ...) so per-test
# derived codes stay correct.  The selftest/aux groups keep the same treatment.
_SHARED_FORMAL = None
_SHARED_AUX = None


def _shared_groups(*, enable_formal):
    """Return the process-wide formal/aux group objects (stable instance name)."""

    global _SHARED_FORMAL, _SHARED_AUX
    if enable_formal and _SHARED_FORMAL is None:
        _SHARED_FORMAL = [
            instantiate_formal(defn, f"WbDataPath.{defn.name}")
            for defn in FORMAL_GROUPS
        ]
    if _SHARED_AUX is None:
        _SHARED_AUX = [
            instantiate_aux(defn, f"WbDataPath.{defn.name}") for defn in AUX_GROUPS
        ]
    return (_SHARED_FORMAL or []), _SHARED_AUX


def _data_class(value):
    if value == 0:
        return coverage_model.DATA_ZERO
    if value == MASK128:
        return coverage_model.DATA_ONES
    if value in (ALT_A, ALT_B):
        return coverage_model.DATA_ALTERNATING
    return coverage_model.DATA_OTHER


class WbDataPathCoverage:
    """Sample every declared coverage group from monitor snapshots.

    Formal group objects are shared process-wide for cross-test aggregation;
    only the derived-history state is per-environment.  ``enable_formal=False``
    (environment self-checks) keeps the formal maps empty so no managed formal
    sample is produced, but the shared objects persist for normal tests.
    """

    def __init__(self, *, enable_formal=True):
        formal, aux = _shared_groups(enable_formal=enable_formal)
        self.formal = list(formal) if enable_formal else []
        self.aux = list(aux)
        self.formal_by_name = {group.definition.name: group for group in self.formal}
        self.aux_by_name = {group.definition.name: group for group in self.aux}
        self._last_wb0_wen = [0] * len(LANES)
        self._last_in_wen = [0] * len(LANES)
        self._idle_span = [0] * len(LANES)
        self._reset_seen = False
        self._recovery_first = True

    def _sample(self, groups, name, fields):
        group = groups.get(name)
        if group is None:
            return
        sample_transaction(group, fields)

    def sample_cycle(self, snapshot, expectation: CycleExpectation) -> None:
        """Sample one post-edge snapshot and its independent expectation."""

        requests = requests_from_snapshot(snapshot)
        any_inject = [request.wen for request in requests]
        injected_lanes = [index for index, wen in enumerate(any_inject) if wen]

        for index, lane in enumerate(LANES):
            wen = snapshot.wb0_wen[index]
            previous = self._last_wb0_wen[index]
            delta = (
                coverage_model.WEN_HOLD
                if wen == previous
                else coverage_model.WEN_RISE
                if wen
                else coverage_model.WEN_FALL
            )
            self._sample(
                self.formal_by_name,
                "wb0_wen_reg",
                {"lane": index, "wen_level": wen, "wen_delta": delta},
            )

            lane_exp = expectation.lanes[index]
            pdest = snapshot.wb0_pdest[index]
            data = snapshot.wb0_data[index]
            # Sample the capture cover point on every edge and every lane: the
            # ``capture`` bin is the edge-before input wen, while the observed
            # pdest/data classes are the wb0 register payload (captured value on
            # a write edge, held value otherwise).  This is what lets all seven
            # lane bins and the not_captured bin be reached from legal stimulus;
            # the earlier sampler only sampled when pdest was 0/0x7f, so no group
            # could ever reach its goal regardless of stimulus.
            self._sample(
                self.formal_by_name,
                "wb0_payload_capture",
                {
                    "lane": index,
                    "capture": 1 if requests[index].wen else 0,
                    "pdest_class": pdest,
                    "data_class": _data_class(data),
                },
            )
            if requests[index].wen:
                self._sample(
                    self.formal_by_name,
                    "lane_map",
                    {"lane": index, "inject": 1},
                )
                self._sample(
                    self.formal_by_name,
                    "b2b_boundary",
                    {
                        "pattern": coverage_model.B2B_BACK_TO_BACK
                        if self._last_in_wen[index]
                        else coverage_model.B2B_SINGLE,
                        "payload_class": _data_class(data),
                    },
                )
            else:
                self._sample(
                    self.formal_by_name,
                    "lane_map",
                    {"lane": index, "inject": 0},
                )
                self._idle_span[index] += 1
                span = (
                    coverage_model.HOLD_SINGLE
                    if self._idle_span[index] == 1
                    else coverage_model.HOLD_MULTI
                )
                self._sample(
                    self.formal_by_name,
                    "wb0_payload_hold",
                    {"lane": index, "hold_span": span},
                )
                if not lane_exp.wb1_known:
                    self._sample(
                        self.formal_by_name,
                        "wb1_data_hold",
                        {"lane": index, "hold_span": span},
                    )
                self._sample(
                    self.formal_by_name,
                    "b2b_boundary",
                    {
                        "pattern": coverage_model.B2B_IDLE,
                        "payload_class": _data_class(data),
                    },
                )

            if lane_exp.wb1_known:
                self._sample(
                    self.formal_by_name,
                    "wb1_data_update",
                    {
                        "lane": index,
                        "wb1_event": 1,
                        "data_class": _data_class(snapshot.wb1_data[index]),
                    },
                )
            else:
                self._sample(
                    self.formal_by_name,
                    "wb1_data_update",
                    {
                        "lane": index,
                        "wb1_event": 0,
                        "data_class": _data_class(snapshot.wb1_data[index]),
                    },
                )

            if self._reset_seen and not snapshot.reset and injected_lanes:
                self._sample(
                    self.formal_by_name,
                    "reset_recovery",
                    {
                        "lane": index,
                        "recovery_write": coverage_model.RECOVERY_FIRST
                        if self._recovery_first
                        else coverage_model.RECOVERY_LATER,
                    },
                )

        if len(injected_lanes) == 1:
            for index in injected_lanes:
                self._sample(
                    self.formal_by_name,
                    "lane_independent",
                    {
                        "lane": index,
                        "isolation": coverage_model.LANE_SINGLE_UPDATE,
                    },
                )
            for index in range(len(LANES)):
                if index not in injected_lanes:
                    self._sample(
                        self.formal_by_name,
                        "lane_independent",
                        {
                            "lane": index,
                            "isolation": coverage_model.LANE_OTHER_HOLD,
                        },
                    )
        elif len(injected_lanes) > 1:
            for index in injected_lanes:
                self._sample(
                    self.formal_by_name,
                    "lane_independent",
                    {
                        "lane": index,
                        "isolation": coverage_model.LANE_MULTI_SAME_CYCLE,
                    },
                )

        self._sample(
            self.aux_by_name,
            "wb0_input_contract_aux",
            {"input_legal": 2 if snapshot.reset else 1},
        )

        self._last_wb0_wen = list(snapshot.wb0_wen)
        self._last_in_wen = list(any_inject)
        if self._reset_seen and not snapshot.reset and injected_lanes:
            self._recovery_first = False

    def sample_reset(self, snapshot, phase="before_edge") -> None:
        """Sample the immediate asynchronous-reset observation.

        ``phase`` records where the assertion fell inside the inter-edge window:
        ``after_edge`` immediately after an acceptance edge, ``before_edge`` in
        the later part of the window before the next sampled rising edge.  The
        same-cycle assertion remains with the open aux group.
        """

        assert_phase = (
            coverage_model.RESET_AFTER_EDGE
            if phase == "after_edge"
            else coverage_model.RESET_BEFORE_EDGE
        )
        cleared = all(wen == 0 for wen in snapshot.wb0_wen)
        self._sample(
            self.formal_by_name,
            "reset_wen",
            {
                "assert_phase": assert_phase,
                "wen_cleared": 1 if cleared else 0,
            },
        )
        for index in range(len(LANES)):
            self._sample(
                self.formal_by_name,
                "reset_data_wb0",
                {
                    "lane": index,
                    "payload_kept": coverage_model.RESET_VALUE_KEPT,
                },
            )
            self._sample(
                self.formal_by_name,
                "reset_data_wb1",
                {
                    "lane": index,
                    "data_kept": coverage_model.RESET_VALUE_KEPT,
                },
            )
        self._sample(
            self.aux_by_name,
            "wb0_input_contract_aux",
            {"input_legal": 2},
        )
        self._reset_seen = True
        self._recovery_first = True
        self._idle_span = [0] * len(LANES)
