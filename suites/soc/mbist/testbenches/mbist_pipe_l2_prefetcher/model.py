"""Stimulus ledger and explicit limits of the available MBIST oracle."""

from dataclasses import dataclass, replace
from types import MappingProxyType

from suites.soc.mbist.testbenches.mbist_pipe_l2_prefetcher.transactions import Command, Phase


# Sources and receiving parties live in the design spec's OPEN rows.
OPEN_CHECKPOINTS = MappingProxyType({
    "CP-INGRESS-CONTRACT": ("OPEN-CONTRACT", "OPEN-PARENT"),
    "CP-CAPTURE-HISTORY": ("OPEN-CONTRACT", "OPEN-PARENT", "OPEN-TARGET"),
    "CP-EGRESS-CONTRACT": ("OPEN-CONTRACT", "OPEN-TARGET"),
    "CP-FIELD-PRECISION": ("OPEN-CONTRACT", "OPEN-TARGET"),
    "CP-READ-CONTRACT": ("OPEN-PARENT", "OPEN-TARGET", "OPEN-CONTRACT"),
    "CP-RESET-CONTRACT": ("OPEN-RESET", "OPEN-TARGET"),
})


@dataclass(frozen=True, slots=True)
class Stimulus:
    """Expected driven levels, derived only from fixture bootstrap and offers."""

    command: Command
    reset: int
    returns: tuple[int, ...]

    @classmethod
    def bootstrap(cls):
        # conftest.native_dut drives these levels before handing off to the agent.
        return cls(Command.idle(), 0, (0,) * 17)

    def with_returns(self, updates):
        values = list(self.returns)
        for update in updates:
            values[update.lane] = update.data
        return replace(self, returns=tuple(values))


@dataclass(frozen=True, slots=True)
class ObservationPlan:
    """One scheduled observation, expressed entirely in fixture/API coordinates."""

    index: int
    edge_index: int
    phase: Phase
    before: Stimulus
    after: Stimulus


class StimulusLedger:
    """Predict local input levels and observation counts from scheduled events."""

    def __init__(self):
        self.stimulus = Stimulus.bootstrap()
        self._observations = 0
        self._edges = 0

    def plan(self, phase, *, command=None, reset=None, returns=()):
        before = self.stimulus
        after = before
        if command is not None:
            after = replace(after, command=command)
        if reset is not None:
            after = replace(after, reset=reset)
        if returns:
            after = after.with_returns(returns)
        rising = phase in (Phase.RISING, Phase.RESET_HOLD, Phase.FIRST_EDGE)
        return ObservationPlan(self._observations + 1, self._edges + rising,
                               phase, before, after)

    def commit(self, plan):
        """Advance the expected history after the scheduled pair has compared."""
        self.stimulus = plan.after
        self._observations = plan.index
        self._edges = plan.edge_index


@dataclass(frozen=True, slots=True)
class Completion:
    """Settled local observation counts with unresolved product obligations.

    None denotes unknown: target acceptance, valid response, completion,
    cancellation and outstanding operations require external evidence.
    """

    observations: int
    rising_edges: int
    open_checkpoints: tuple[str, ...] = tuple(OPEN_CHECKPOINTS)
    accepted: None = None
    completed: None = None
    cancelled: None = None
    responded: None = None
    outstanding: None = None
