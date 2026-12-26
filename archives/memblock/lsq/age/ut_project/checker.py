"""Independent checker and coverage consumption path for AgeDetector_36.

The checker receives the request and the immutable DriveStable/RisingEdge
snapshots captured by the SamplingMonitor pair.  It validates the legal input
domain, computes expected io_out[11:0] from the independent ordered-arrival
model, compares both pre-edge and legal post-edge snapshots with a Toffee
Scoreboard, then samples the functional coverage model from the same compared
snapshots.  A stale-ready post-edge snapshot is explicitly out-of-domain and is
neither compared nor sampled.
"""

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Tuple

from toffee import Scoreboard

from coverage import AgeCoverage, BeatObservation
from model import AgeModel, BeatPlan
from transactions import BeatRequest, FacilityError

INPUT_FIELDS: Tuple[str, ...] = (
    "reset",
    "io_enq_0",
    "io_enq_1",
    "io_enq_2",
    "io_deq",
    "io_ready",
)
OUTPUT_FIELD = "io_out"


def _as_snapshot_dict(snapshot: Any, phase: str) -> Dict[str, int]:
    if hasattr(snapshot, "as_dict"):
        data = snapshot.as_dict()
    elif isinstance(snapshot, Mapping):
        data = dict(snapshot)
    else:
        raise FacilityError(
            f"{phase} snapshot must be a BundleValue or mapping, got {type(snapshot)!r}"
        )
    return {str(key): int(value) for key, value in data.items()}


class AgeChecker:
    """Compare real io_out snapshots against the independent arrival model."""

    def __init__(
        self,
        coverage: AgeCoverage,
        *,
        model: Optional[AgeModel] = None,
        name: str = "agedetector36",
    ) -> None:
        self.coverage = coverage
        self.model = model if model is not None else AgeModel()
        self.scoreboard = Scoreboard(f"{name}.io_out")
        self.compared_beats = 0
        self.pre_compared = 0
        self.post_compared = 0
        self.post_out_of_domain = 0
        self.failures = 0
        self.selected_ids = set()
        self._prev: Optional[Dict[str, Any]] = None

    @staticmethod
    def _verify_driven_inputs(
        request: BeatRequest, snapshot: Dict[str, int], phase: str
    ) -> None:
        expected = request.as_drive_values()
        for field in INPUT_FIELDS:
            if field not in snapshot:
                raise FacilityError(f"{phase} snapshot missing input field {field!r}")
            actual = int(snapshot[field])
            if actual != int(expected[field]):
                raise FacilityError(
                    f"{phase} snapshot {field}={actual:#x} differs from driven "
                    f"value {expected[field]:#x}"
                )
        if OUTPUT_FIELD not in snapshot:
            raise FacilityError(f"{phase} snapshot missing public output io_out")

    def observe(
        self,
        request: BeatRequest,
        pre_snapshot: Any,
        post_snapshot: Any,
        *,
        scenario: str = "",
    ) -> BeatObservation:
        """Validate, compare pre/post outputs, sample coverage, advance state."""
        plan: BeatPlan = self.model.evaluate(request)
        pre = _as_snapshot_dict(pre_snapshot, "pre")
        post = _as_snapshot_dict(post_snapshot, "post")
        self._verify_driven_inputs(request, pre, "pre")
        self._verify_driven_inputs(request, post, "post")

        pre_actual = int(pre[OUTPUT_FIELD])
        post_actual = int(post[OUTPUT_FIELD])

        try:
            self.scoreboard.check(expected=plan.pre_expected, actual=pre_actual)
        except BaseException:
            self.failures += 1
            raise
        self.pre_compared += 1

        if plan.post_legal:
            assert plan.post_expected is not None
            try:
                self.scoreboard.check(expected=plan.post_expected, actual=post_actual)
            except BaseException:
                self.failures += 1
                raise
            self.post_compared += 1
        else:
            self.post_out_of_domain += 1

        self.compared_beats += 1
        if pre_actual:
            self.selected_ids.add(pre_actual.bit_length() - 1)
        if plan.post_legal and post_actual:
            self.selected_ids.add(post_actual.bit_length() - 1)

        prev = self._prev
        obs = BeatObservation(
            reset=request.reset,
            enq_0=request.enq_0,
            enq_1=request.enq_1,
            enq_2=request.enq_2,
            deq=request.deq,
            ready=request.ready,
            pre_io_out=pre_actual,
            post_io_out=post_actual,
            pre_alive=plan.pre_alive,
            pre_order=plan.pre_order,
            post_alive=plan.post_alive,
            post_order=plan.post_order,
            pre_legal=True,
            pre_compared=True,
            pre_matched=True,
            post_legal=plan.post_legal,
            post_compared=plan.post_legal,
            post_matched=True,
            prev_phase_valid=prev is not None,
            prev_ready=int(prev["ready"]) if prev else 0,
            prev_io_out=int(prev["io_out"]) if prev else 0,
            prev_alive=int(prev["alive"]) if prev else 0,
            prev_order=tuple(prev["order"]) if prev else (),
            prev_pre_alive=int(prev["pre_alive"]) if prev else 0,
            prev_pre_order=tuple(prev["pre_order"]) if prev else (),
            prev_enq=tuple(prev["enq"]) if prev else (0, 0, 0),
            prev_deq=int(prev["deq"]) if prev else 0,
            ever_enqueued_before=plan.ever_enqueued_before,
            scenario=scenario,
        )
        self.coverage.sample_beat(obs)
        self.model.commit(plan)
        self._prev = {
            "ready": request.ready,
            "io_out": post_actual,
            "alive": plan.post_alive,
            "order": plan.post_order,
            "pre_alive": plan.pre_alive,
            "pre_order": plan.pre_order,
            "enq": request.enq_ports,
            "deq": request.deq,
        }
        return obs

    def summary(self) -> Dict[str, Any]:
        status = self.scoreboard.status
        alive, order = self.model.snapshot()
        return {
            "compared_beats": self.compared_beats,
            "pre_compared": self.pre_compared,
            "post_compared": self.post_compared,
            "post_out_of_domain": self.post_out_of_domain,
            "failures": self.failures,
            "selected_ids": tuple(sorted(self.selected_ids)),
            "model_alive": alive,
            "model_order": order,
            "scoreboard_checked": status.checked,
            "scoreboard_passed": status.passed,
            "scoreboard_failed": status.failed,
        }
