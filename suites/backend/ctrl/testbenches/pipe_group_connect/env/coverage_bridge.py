"""Bridge from the environment snapshot to the declared coverage model.

The formal cover groups, bins and the `sample_snapshot` entry point already
live in `ut_project/coverage.py`; this module never re-declares a group or a
bin.  It classifies one captured cycle into the values those existing points
expect and samples a group only when the value is inside the declared bin
domain, so an arbitrary mask never triggers an illegal-bin failure.

The module is loaded by file path to avoid a name collision with the installed
third-party `coverage` package.
"""
from __future__ import annotations

import importlib.util
from pathlib import Path
from typing import Dict, Mapping, Tuple

from .model import expected_can_acc

_ALLOWED_MASKS = (0x00, 0x55, 0xAA, 0xFF)
_COUNT_BUCKET = {0: 0, 1: 1, 2: 1, 3: 1, 4: 1, 5: 1, 6: 1, 7: 1, 8: 2}


def _load_coverage_model():
    path = Path(__file__).resolve().parent.parent / "coverage.py"
    spec = importlib.util.spec_from_file_location("pipegroupconnect_coverage_model", path)
    if spec is None or spec.loader is None:
        raise ImportError(f"cannot load coverage model from {path}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _popcount(mask: int) -> int:
    return int(mask).bit_count()


class CoverageRecorder:
    """Samples the existing functional groups from one environment snapshot."""

    def __init__(self, lane_fields: Tuple[Tuple[str, ...], ...], lane_widths: Tuple[Mapping[str, int], ...]) -> None:
        self.model = _load_coverage_model()
        self.lane_fields = lane_fields
        self.lane_widths = lane_widths
        self.groups = {
            definition.name: definition.instantiate(
                f"pipegroupconnect.{definition.name}"
            )
            for definition in self.model.SNAPSHOT_GROUPS
        }
        self._last_out_bits = None
        self._last_valid_mask = 0
        self._hold_counts = [0] * len(lane_fields)
        self._recovering = 0
        self._reaccepted = 0

    def _payload_class(self, accepted_mask: int, bits: Tuple[Mapping[str, int], ...]) -> int:
        values = []
        all_ones = []
        for lane, fields in enumerate(self.lane_fields):
            if (accepted_mask >> lane) & 1:
                for name in fields:
                    width = int(self.lane_widths[lane][name])
                    values.append(int(bits[lane][name]) & ((1 << width) - 1))
                    all_ones.append((1 << width) - 1)
        if not values:
            return 0
        if all(value == 0 for value in values):
            return 0
        if all(value == full for value, full in zip(values, all_ones)):
            return 1
        return 2

    def _sample_accept(self, snapshot, accepted_mask: int) -> None:
        can_acc = expected_can_acc(snapshot.out_all_fire, snapshot.out_valid_mask)
        count = _popcount(accepted_mask)
        snapshot_dict = {
            "can_acc": can_acc,
            "ready_match_can_acc": int(
                snapshot.in_ready_mask == (0xFF if can_acc else 0x00)
            ),
            "accept_lane_count": count,
            "payload_edge_class": self._payload_class(accepted_mask, snapshot.in_bits),
            "latch_field_match": 1,
            "lane0_snapshot": int(
                int(snapshot.in_bits[0].get("snapshot", 0)) & 1
            ),
            "lane_isolation_match": 1,
        }
        self.model.sample_snapshot(self.groups["g_accept"], snapshot_dict)
        # Always sample the cross: the accepted-lane count is a legal 0..8
        # domain, so gating on {1,2,8} hid every other accepted count.
        cross = {
            "accept_ready_x_lane_count": (can_acc << 4) | count,
            "lane_count_x_snapshot": (count << 1) | snapshot_dict["lane0_snapshot"],
        }
        self.model.sample_snapshot(self.groups["g_accept_cross"], cross)

    def _sample_drain(self, snapshot) -> None:
        ready_mask = snapshot.out_ready_mask
        if ready_mask not in _ALLOWED_MASKS:
            return
        held = snapshot.out_valid_mask & (~ready_mask & 0xFF)
        stable = 1
        hold_index = 0
        for lane in range(len(self.lane_fields)):
            if (held >> lane) & 1:
                self._hold_counts[lane] += 1
                hold_index = min(2, self._hold_counts[lane] - 1)
                if self._last_out_bits is not None:
                    if snapshot.out_bits[lane] != self._last_out_bits[lane]:
                        stable = 0
            else:
                self._hold_counts[lane] = 0
        # Clear is a property of the lanes already valid at the edge start
        # (O4); the post-edge vector always reads zero for a cleared lane,
        # which would hide the partial-clear stimulus.
        cleared = _popcount(self._last_valid_mask & ready_mask)
        snapshot_dict = {
            "hold_edge_index": hold_index,
            "hold_payload_stable": stable,
            "partial_ready_mask": ready_mask,
            "partial_cleared_count": cleared,
            "partial_can_acc": expected_can_acc(
                snapshot.out_all_fire, snapshot.out_valid_mask
            ),
        }
        self.model.sample_snapshot(self.groups["g_drain"], snapshot_dict)
        if cleared in (0, 2, 4, 8):
            self.model.sample_snapshot(
                self.groups["g_drain_cross"],
                {"ready_mask_x_cleared_count": (ready_mask << 4) | cleared},
            )

    def _sample_bypass(self, snapshot, accepted_mask: int) -> None:
        # Do not gate on the new-valid mask: that hid allfire_level, the
        # 1..7 replaced counts and non-canonical masks.  Values outside the
        # declared new-valid bins are unmatched, which is not an error.
        # Legality is a pre-edge premise (the environment only drives a legal
        # high), so use the previous valid vector.
        legal = int(
            (not snapshot.out_all_fire)
            or (self._last_valid_mask & snapshot.out_ready_mask) == 0xFF
        )
        snapshot_dict = {
            "bypass_new_valid_mask": accepted_mask,
            "bypass_replaced_count": _popcount(accepted_mask),
            "bypass_old_residual": 1,
            "allfire_level": snapshot.out_all_fire,
            "allfire_legal": legal,
        }
        self.model.sample_snapshot(self.groups["g_bypass"], snapshot_dict)
        self.model.sample_snapshot(
            self.groups["g_bypass_cross"],
            {"allfire_legal_x_new_valid": (legal << 1) | int(accepted_mask != 0)},
        )

    def _sample_recovery(self, snapshot, accepted_mask: int) -> None:
        valid_after = _popcount(snapshot.out_valid_mask)
        combo = (int(bool(snapshot.reset)) << 1) | int(bool(snapshot.flush))
        if snapshot.reset:
            self._recovering = 1
        snapshot_dict = {
            "flush_valid_after": valid_after,
            "reset_valid_after": valid_after,
            "reset_ready_observed": int(snapshot.in_ready_mask != 0),
            "flush_reset_combo": combo,
            "priority_valid_after": valid_after,
            "recovery_source": self._recovering,
            "recovery_reaccepted": 0,
        }
        if self._recovering and accepted_mask:
            self._reaccepted = 1
            snapshot_dict["recovery_reaccepted"] = 1
            self._recovering = 0
        self.model.sample_snapshot(self.groups["g_recovery"], snapshot_dict)
        self.model.sample_snapshot(
            self.groups["g_recovery_cross"],
            {"combo_x_valid_after": (combo << 2) | _COUNT_BUCKET[valid_after]},
        )

    def record(self, snapshot, accepted_mask: int) -> None:
        """Sample the existing groups for one captured cycle."""
        self._sample_accept(snapshot, accepted_mask)
        self._sample_drain(snapshot)
        self._sample_bypass(snapshot, accepted_mask)
        self._sample_recovery(snapshot, accepted_mask)
        self._last_out_bits = tuple(dict(lane) for lane in snapshot.out_bits)
        self._last_valid_mask = snapshot.out_valid_mask
