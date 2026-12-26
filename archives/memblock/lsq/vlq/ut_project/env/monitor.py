"""Rising-edge snapshot monitor for the VirtualLoadQueue environment.

The monitor captures one immutable full-channel snapshot at every clock rising
edge (stable phase, after inputs settle and registered outputs update).  The
same snapshot is the only input to the independent checker and to functional
coverage sampling.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Mapping, Tuple

from toffee import RisingEdge, SamplingMonitor

__all__ = [
    "COVERAGE_CLASSIFICATION_DEFAULTS",
    "CycleSnapshot",
    "CycleMonitor",
    "capture_snapshot",
]


# Classification keys required by ut_project/coverage.py.  Values are filled by
# the monitor/independent ledger; defaults mean "no classified observation on
# this edge" and are never expected DUT values.
COVERAGE_CLASSIFICATION_DEFAULTS: Dict[str, Any] = {
    "toxic_invalid_payload": False,
    "reset_context": "",
    "post_reset_baseline": False,
    "post_reset_new_closure": False,
    "reset_leak_free": False,
    "interval_closure": "",
    "suppress_repeat_ge2": False,
    "head_blocked_ge3": False,
    "completion_once": False,
    "release_prefix_pattern": "",
    "release_conservation": False,
    "young_completed_blocked": False,
    "timing_phase_event": "",
    "continuous_batch_mode": "",
    "no_repeat_scan_observed": False,
    "reuse_stage": "",
    "multi_lap_observed": False,
    "cancel_scope": "",
    "rob_wrap_redirect": False,
    "redirect_same_dispatch_cancelled": False,
    "cancelled_not_released": False,
    "survivor_released": False,
    "recover_kind": "",
    "recover_phase": "",
    "old_release_during_recover": False,
    "recover_tail_class": "",
    "recover_stall_released": False,
    "race_event": "",
    "race_ledger_balanced": False,
    "race_cancelled_not_revived": False,
    "race_reuse_no_release_before_wb": False,
    "idle_context": "",
    "idle_drain_stable": False,
    "idle_pipeline_advanced": False,
    "capacity_event": "",
    "capacity_no_loss": False,
    "capacity_ledger_balanced": False,
    "wrap_backward_observed": False,
}

ENQ_TUPLE_FIELDS = (
    "valid",
    "rob_flag",
    "rob_value",
    "is_former",
    "lq_flag",
    "lq_value",
    "num_ls_elem",
)
LDIN_TUPLE_FIELDS = ("valid", "lq_idx_value", "update_addr_valid", "need_rep")
REDIRECT_TUPLE_FIELDS = ("valid", "level", "rob_flag", "rob_value", "is_former")
OUT_TUPLE_FIELDS = (
    "ld_wb_ptr_flag",
    "ld_wb_ptr_value",
    "lq_deq_valid",
    "lq_deq_bits",
    "lq_redirect_valid",
    "lq_redirect_flag",
    "lq_redirect_value",
    "lq_recover_stall",
)


def _as_int(value: Any) -> int:
    x_mask = getattr(value, "x_mask", 0)
    if callable(x_mask):
        x_mask = x_mask()
    if int(x_mask):
        raise ValueError("sampled signal contains unknown X bits: %r" % (value,))
    if isinstance(value, bool):
        return int(value)
    if isinstance(value, int):
        return value
    raw = getattr(value, "value", None)
    if isinstance(raw, int):
        return raw
    return int(value)


@dataclass(frozen=True, slots=True)
class CycleSnapshot:
    """Immutable full-channel rising-edge observation."""

    tick: int
    reset: int
    enq: Tuple[Tuple[int, ...], ...]
    ldin: Tuple[Tuple[int, ...], ...]
    redirect: Tuple[int, ...]
    out: Tuple[int, ...]

    @property
    def enq_valid_mask(self) -> int:
        return sum((1 << index) for index, lane in enumerate(self.enq) if lane[0])

    @property
    def ldin_valid_mask(self) -> int:
        return sum((1 << index) for index, lane in enumerate(self.ldin) if lane[0])

    @property
    def ldin_update_addr_valid_mask(self) -> int:
        return sum(
            (1 << index) for index, lane in enumerate(self.ldin) if lane[2]
        )

    @property
    def ldin_need_rep_mask(self) -> int:
        return sum((1 << index) for index, lane in enumerate(self.ldin) if lane[3])

    @property
    def toxic_invalid_payload(self) -> bool:
        for lane in self.enq:
            if lane[0] == 0 and any(lane[1:]):
                return True
        for lane in self.ldin:
            if lane[0] == 0 and any(lane[1:]):
                return True
        if self.redirect[0] == 0 and any(self.redirect[1:]):
            return True
        return False

    def raw_output_dict(self) -> Dict[str, int]:
        return dict(zip(OUT_TUPLE_FIELDS, self.out))

    def to_coverage_snapshot(
        self, classifications: Mapping[str, Any] | None = None
    ) -> Dict[str, Any]:
        """Build the single dict consumed by coverage.sample_snapshot."""
        raw = {
            "reset": int(self.reset),
            "enq_valid_mask": self.enq_valid_mask,
            "enq_num_ls_elem": [int(lane[6]) for lane in self.enq],
            "ldin_valid_mask": self.ldin_valid_mask,
            "ldin_lq_idx": [int(lane[1]) for lane in self.ldin],
            "ldin_update_addr_valid_mask": self.ldin_update_addr_valid_mask,
            "ldin_need_rep_mask": self.ldin_need_rep_mask,
            "redirect_valid": int(self.redirect[0]),
            "redirect_level": int(self.redirect[1]),
            "redirect_rob_flag": int(self.redirect[2]),
            "redirect_rob_value": int(self.redirect[3]),
            "redirect_is_former": int(self.redirect[4]),
            "deq_valid": int(self.out[2]),
            "deq_bits": int(self.out[3]),
            "ld_wb_ptr_flag": int(self.out[0]),
            "ld_wb_ptr_value": int(self.out[1]),
            "redirect_out_valid": int(self.out[4]),
            "redirect_out_flag": int(self.out[5]),
            "redirect_out_value": int(self.out[6]),
            "recover_stall": int(self.out[7]),
        }
        snapshot = dict(COVERAGE_CLASSIFICATION_DEFAULTS)
        snapshot.update(raw)
        snapshot["toxic_invalid_payload"] = self.toxic_invalid_payload
        if classifications:
            unknown = sorted(set(classifications) - set(COVERAGE_CLASSIFICATION_DEFAULTS))
            if unknown:
                raise KeyError(
                    "unknown coverage classification keys: " + ", ".join(unknown)
                )
            snapshot.update(classifications)
        return snapshot


def _sample_field(sample: Any, name: str) -> int:
    if name not in sample:
        raise KeyError("bound port sample missing field %r" % name)
    return _as_int(sample[name])


def capture_snapshot(ports, event) -> CycleSnapshot:
    """Synchronously read all bound pins into one immutable snapshot."""
    sample = ports.sample()
    enq = []
    for lane_index in range(8):
        lane = sample["enq"][lane_index]
        enq.append(tuple(_sample_field(lane, name) for name in ENQ_TUPLE_FIELDS))
    ldin = []
    for lane_index in range(3):
        lane = sample["ldin"][lane_index]
        ldin.append(tuple(_sample_field(lane, name) for name in LDIN_TUPLE_FIELDS))
    redirect_sample = sample["redirect"]
    redirect = tuple(
        _sample_field(redirect_sample, name) for name in REDIRECT_TUPLE_FIELDS
    )
    out_sample = sample["out"]
    out = tuple(_sample_field(out_sample, name) for name in OUT_TUPLE_FIELDS)
    return CycleSnapshot(
        tick=int(getattr(event, "tick", -1)),
        reset=_sample_field(sample, "reset"),
        enq=tuple(enq),
        ldin=tuple(ldin),
        redirect=redirect,
        out=out,
    )


class CycleMonitor(SamplingMonitor):
    """Lossless rising-edge snapshot monitor with capture accounting."""

    def __init__(self, clock, ports, *, capacity: int = 1024) -> None:
        self.ports = ports
        self.captured_count = 0
        super().__init__(
            RisingEdge(clock),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event) -> CycleSnapshot:
        snapshot = capture_snapshot(self.ports, event)
        self.captured_count += 1
        return snapshot
