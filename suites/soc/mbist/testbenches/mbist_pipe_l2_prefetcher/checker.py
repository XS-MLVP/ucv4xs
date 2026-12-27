"""Compare local sampling and input delivery independently of RTL behavior."""

from dataclasses import fields

from toffee import Scoreboard

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.coverage import LANES
from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, Phase


class MbistChecker:
    """Check fixture expectations at each observed event.

    Open producer/consumer contracts leave acceptance, response validity,
    cancellation and product output values unresolved. No functional CP is
    eligible as a consequence of an input-delivery or sampling check.
    """

    def __init__(self):
        self._scoreboard = Scoreboard("mbist.environment")

    def _check(self, expected, actual, context):
        try:
            self._scoreboard.check(expected=expected, actual=actual)
        except AssertionError as exc:
            raise AssertionError(f"{context}: expected={expected!r}, actual={actual!r}") from exc

    def check_stimulus(self, expected, frame, context):
        self._check(expected.reset, frame.reset, f"{context}.reset")
        for field in fields(Command):
            self._check(getattr(expected.command, field.name), getattr(frame.command, field.name),
                        f"{context}.command.{field.name}")
        self._check(len(expected.returns), len(frame.lanes), f"{context}.lane_count")
        for lane, value in enumerate(expected.returns):
            actual = frame.lanes[lane]
            self._check(lane, actual.lane, f"{context}.lane[{lane}].identity")
            self._check(value, actual.return_data, f"{context}.lane[{lane}].return_data")

    def check_idle_edge(self, observation):
        """Check the fixed production idle property on one frozen rising-edge pair."""
        context = f"idle.edge[{observation.edge_index}]"
        before, after = observation.before, observation.after
        self._check(Phase.RISING, observation.phase, f"{context}.phase")
        self._check((0, 1), (before.clock, after.clock), f"{context}.clock")
        for label, sample in (("before", before), ("after", after)):
            self._check(0, sample.reset, f"{context}.{label}.reset")
            self._check(Command.idle(), sample.command, f"{context}.{label}.command")

        # The operator's boundary property fixes every enable at zero.
        # The source is independent of the leaf's outputs and routing logic.
        self._check(LANES, tuple(lane.lane for lane in after.lanes), f"{context}.lanes")
        for lane in after.lanes:
            self._check(0, lane.read_enable, f"{context}.lane[{lane.lane}].re")
            self._check(0, lane.write_enable, f"{context}.lane[{lane.lane}].we")

    def check_reset_quiet(self, observation):
        """Check the bounded no-transaction property across the ordinary reset sequence."""
        expected_reset = {
            Phase.RESET_ASSERT: (0, 1),
            Phase.RESET_HOLD: (1, 1),
            Phase.RESET_RELEASE: (1, 0),
            Phase.FIRST_EDGE: (0, 0),
        }.get(observation.phase)
        context = f"reset.phase[{observation.phase.value}]"
        self._check(True, expected_reset is not None, f"{context}.supported")
        before, after = observation.before, observation.after
        self._check(expected_reset, (before.reset, after.reset), f"{context}.reset")
        if observation.phase in (Phase.RESET_HOLD, Phase.FIRST_EDGE):
            self._check((0, 1), (before.clock, after.clock), f"{context}.clock")
        else:
            self._check(True, before.clock == after.clock, f"{context}.clock")

        # With no producer read/write request, reset transitions and the first
        # deasserted edge must not initiate a target read or write.
        for label, sample in (("before", before), ("after", after)):
            self._check(Command.idle(), sample.command, f"{context}.{label}.command")
            self._check(LANES, tuple(lane.lane for lane in sample.lanes),
                        f"{context}.{label}.lanes")
            for lane in sample.lanes:
                self._check(0, lane.read_enable,
                            f"{context}.{label}.lane[{lane.lane}].re")
                self._check(0, lane.write_enable,
                            f"{context}.{label}.lane[{lane.lane}].we")

    def check_completion(self, completion, *, observations, edges):
        self._check(observations, completion.observations, "finish.observations")
        self._check(edges, completion.rising_edges, "finish.rising_edges")

    def check_plan(self, observation, plan):
        location = f"event[{plan.index}].{plan.phase.value}"
        self._check(plan.index, observation.index, f"{location}.index")
        self._check(plan.edge_index, observation.edge_index, f"{location}.edge_index")
        # The label comes from the API schedule. The observed clock and reset
        # levels are checked separately to verify the physical phase.
        return self.check_observation(observation, plan.before, plan.after)

    def check_observation(self, observation, expected_before, expected_after):
        location = f"event[{observation.index}].{observation.phase.value}"
        before, after = observation.before, observation.after
        self.check_stimulus(expected_before, before, f"{location}.before")
        self.check_stimulus(expected_after, after, f"{location}.after")
        rising = observation.phase in (Phase.RISING, Phase.RESET_HOLD, Phase.FIRST_EDGE)
        levels = (before.clock, after.clock)
        if rising:
            self._check((0, 1), levels, f"{location}.clock")
        else:
            self._check(True, levels in ((0, 0), (1, 1)), f"{location}.clock{levels}")
        return frozenset()
