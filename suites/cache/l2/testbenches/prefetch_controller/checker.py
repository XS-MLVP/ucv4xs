"""Check input arrival, phase, named degree bits and per-event completion."""

from dataclasses import asdict, dataclass

from toffee import Scoreboard

from suites.cache.l2.testbenches.prefetch_controller.model import CHARACTERIZED_DEGREES, DEGREE_BASIS, FACILITY_BASIS


@dataclass(frozen=True)
class Completion:
    offered: int
    arrivals_checked: int
    output_frames_compared: int
    degree_fields_compared: int
    input_basis: str = FACILITY_BASIS
    degree_basis: str = DEGREE_BASIS


def _inputs(sample):
    return {
        "reset": sample.reset,
        "training": sample.feedback.training,
        "valid": sample.feedback.valid,
        "latency": sample.feedback.latency,
    }


class PrefetchChecker:
    def __init__(self, obligations):
        self._obligations = obligations
        self._snapshots = []
        self._input_checks = {}
        self._comparisons = {}
        self._inputs = Scoreboard(FACILITY_BASIS)
        self._degrees = Scoreboard(DEGREE_BASIS)
        self._expected_degree_fields = asdict(CHARACTERIZED_DEGREES)

    @property
    def snapshots(self):
        return tuple(self._snapshots)

    @property
    def checked_uids(self):
        return tuple(self._input_checks)

    @property
    def compared_fields(self):
        return dict(self._comparisons)

    def observe(self, snapshot, *, observe_arrival=None):
        uid = snapshot.uid
        if uid != len(self._snapshots) or uid >= len(self._obligations):
            raise AssertionError(f"unexpected, missing or duplicate snapshot uid={uid}; "
                                 f"next uid={len(self._snapshots)}")
        plan = self._obligations[uid]
        before, stable, rise = snapshot.before, snapshot.stable, snapshot.rise
        edge_inputs = snapshot.edge_inputs
        if self._snapshots:
            previous = self._snapshots[-1].stable
            if before.when.tick != previous.when.tick + previous.clock:
                raise AssertionError(f"uid={uid}: unexpected clock progression between snapshots")
            if before.when.order <= previous.when.order:
                raise AssertionError(f"uid={uid}: observations out of order between snapshots")
        if not plan.expects_rising_edge:
            phase_ok = (
                rise is None and edge_inputs is None and (before.clock, stable.clock) == (0, 0)
                and before.when.tick == stable.when.tick
                and before.when.order < stable.when.order
            )
        else:
            phase_ok = (
                rise is not None and edge_inputs is not None and edge_inputs.when == rise
                and (before.clock, edge_inputs.clock, stable.clock) == (0, 1, 1)
                and before.when.tick + 1 == rise.tick == stable.when.tick
                and before.when.order < rise.order < stable.when.order
            )
        if not phase_ok:
            raise AssertionError(
                f"uid={uid}: invalid sampling phase: {before}, {rise}, {edge_inputs}, {stable}"
            )

        if observe_arrival is not None:
            observe_arrival(snapshot)
        planned_fields = dict(training=plan.feedback.training, valid=plan.feedback.valid,
                              latency=plan.feedback.latency)
        self._inputs.check(
            expected={**planned_fields, "reset": plan.reset_before}, actual=_inputs(before)
        )
        expected_stable = {**planned_fields, "reset": plan.reset_after}
        if edge_inputs is not None:
            self._inputs.check(expected=expected_stable, actual=_inputs(edge_inputs))
        self._inputs.check(expected=expected_stable, actual=_inputs(stable))
        self._input_checks[uid] = None
        actual = snapshot.degrees.named()
        self._degrees.check(expected=self._expected_degree_fields, actual=actual)
        self._comparisons[uid] = tuple(actual)
        self._snapshots.append(snapshot)

    def finish(self):
        expected = tuple(plan.uid for plan in self._obligations)
        if self.checked_uids != expected or tuple(self._comparisons) != expected:
            missing_inputs = sorted(set(expected) - self._input_checks.keys())
            missing_outputs = sorted(set(expected) - self._comparisons.keys())
            raise AssertionError(f"incomplete replay: missing arrivals {missing_inputs}, "
                                 f"missing degree comparisons {missing_outputs}")
        return Completion(len(expected), len(self._input_checks), len(self._comparisons),
                          sum(len(fields) for fields in self._comparisons.values()))
