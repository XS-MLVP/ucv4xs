"""Cycle-level protocol checker and completion ledger for LoadUnitS0.

The DUT has a single-cycle combinational acceptance path and one registered
output (pipeOut).  Each rising-edge snapshot therefore captures, in one
atomic observation, the accepted lane (valid&ready at the edge) and the
post-edge pipeOut response.  This module checks the environment-level
contract (acceptance -> single response, static entrance identity, no extra
or missing response, reset clearing pipeOut.valid) and tracks offered /
accepted / completed / cancelled / outstanding counts per source.

Full payload expectations belong to the independent reference model added in
later stages; this checker never derives expected values from DUT outputs.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Mapping

from toffee import Scoreboard
from toffee.scoreboard import ScoreboardMismatch

from env.monitor import snapshot_value


class CheckerError(AssertionError):
    """Protocol/completion contract violation at a specific tick."""


LANES = ("unalign_tail", "replay", "fast_replay", "ldin")
SOURCES = ("unalign_tail", "replay_hi", "replay_lo", "fast_replay", "ldin")

# Independent static entrance encoding table from design spec R-LANE-ENTR.
_STATIC_ENTRANCE = {
    "unalign_tail": 0x01,
    "replay_hi": 0x02,
    "replay_lo": 0x08,
    "ldin": 0x40,
}


@dataclass(frozen=True, slots=True)
class AcceptedTransaction:
    """One accepted input transaction and its same-edge response obligation."""

    tick: int
    lane: str
    source: str
    expected_entrance: int
    request_value: int
    snapshot: Any


@dataclass(frozen=True, slots=True)
class CycleObservation:
    """Summary recorded for one rising-edge snapshot."""

    tick: int
    reset: bool
    offered_lanes: tuple[str, ...]
    accepted: tuple[AcceptedTransaction, ...]
    response_valid: bool
    response_entrance: int | None


def _source_for_lane(snapshot: Any, lane: str) -> str:
    if lane != "replay":
        return lane
    entrance = snapshot_value(snapshot, "inputs.replay.bits.entrance")
    return "replay_hi" if (entrance & 0x02) else "replay_lo"


def _expected_entrance(snapshot: Any, lane: str, source: str) -> int:
    if lane == "fast_replay":
        raw = snapshot_value(snapshot, "inputs.fast_replay.bits.entrance")
        return (raw & 0xF8) | ((raw & 0x07) | 0x04)
    return _STATIC_ENTRANCE[source]


class DutCycleChecker:
    """Observe immutable cycle snapshots and enforce completion obligations."""

    def __init__(self, *, max_history: int = 4096) -> None:
        self.scoreboard = Scoreboard("loadunits0.cycle")
        self._pending: list[AcceptedTransaction] = []
        self.offered = {lane: 0 for lane in LANES}
        self.accepted = {source: 0 for source in SOURCES}
        self.completed = {source: 0 for source in SOURCES}
        self.cancelled = {source: 0 for source in SOURCES}
        self.checked_cycles = 0
        self.observations: deque[CycleObservation] = deque(maxlen=max_history)
        self.last_observation: CycleObservation | None = None

    def _score_check(
        self,
        tick: int,
        checkpoint: str,
        expected: Any,
        actual: Any,
    ) -> None:
        expected_record = {"checkpoint": checkpoint, "value": expected}
        actual_record = {"checkpoint": checkpoint, "value": actual}
        try:
            self.scoreboard.check(
                expected=expected_record,
                actual=actual_record,
            )
        except ScoreboardMismatch as error:
            raise CheckerError(
                f"tick {tick}: {checkpoint} mismatch: "
                f"expected={expected!r}, actual={actual!r}"
            ) from error

    @property
    def outstanding(self) -> int:
        return len(self._pending)

    def observe(self, snapshot: Any) -> CycleObservation:
        tick = int(getattr(snapshot, "tick", 0))
        reset = snapshot_value(snapshot, "inputs.reset")
        response_valid = snapshot_value(snapshot, "outputs.pipe_out.valid")

        if reset:
            for pending in self._pending:
                self.cancelled[pending.source] += 1
            self._pending.clear()
            self._score_check(
                tick,
                "reset.pipeOut_valid",
                0,
                response_valid,
            )
            observation = CycleObservation(
                tick=tick,
                reset=True,
                offered_lanes=(),
                accepted=(),
                response_valid=bool(response_valid),
                response_entrance=None,
            )
            self.checked_cycles += 1
            self.observations.append(observation)
            self.last_observation = observation
            return observation

        accepted_lanes: list[str] = []
        offered_lanes: list[str] = []
        for lane in LANES:
            valid = snapshot_value(snapshot, f"inputs.{lane}.valid")
            ready = snapshot_value(snapshot, f"outputs.ready.{lane}")
            if valid and ready:
                accepted_lanes.append(lane)
            elif valid and not ready:
                offered_lanes.append(lane)

        for lane in offered_lanes:
            self.offered[lane] += 1

        if len(accepted_lanes) > 1:
            raise CheckerError(
                f"tick {tick}: multiple input lanes accepted simultaneously: "
                f"{accepted_lanes}"
            )

        expected_response = 1 if accepted_lanes else 0
        self._score_check(
            tick,
            "pipeOut.valid_vs_acceptance",
            expected_response,
            response_valid,
        )

        accepted_transactions: list[AcceptedTransaction] = []
        response_entrance: int | None = None
        if accepted_lanes:
            lane = accepted_lanes[0]
            source = _source_for_lane(snapshot, lane)
            expected_entrance = _expected_entrance(snapshot, lane, source)
            response_entrance = snapshot_value(
                snapshot, "outputs.pipe_out.bits.entrance"
            )
            self._score_check(
                tick,
                f"pipeOut.entrance[{source}]",
                expected_entrance,
                response_entrance,
            )
            if lane == "replay":
                request_value = snapshot_value(
                    snapshot, "inputs.replay.bits.uop_robIdx_value"
                )
            elif lane == "unalign_tail":
                request_value = snapshot_value(
                    snapshot, "inputs.unalign_tail.bits.uop_robIdx_value"
                )
            elif lane == "fast_replay":
                request_value = snapshot_value(
                    snapshot, "inputs.fast_replay.bits.uop_robIdx_value"
                )
            else:
                request_value = snapshot_value(
                    snapshot, "inputs.ldin.bits.robIdx_value"
                )
            transaction = AcceptedTransaction(
                tick=tick,
                lane=lane,
                source=source,
                expected_entrance=expected_entrance,
                request_value=request_value,
                snapshot=snapshot,
            )
            accepted_transactions.append(transaction)
            self.accepted[source] += 1
            self.completed[source] += 1

        if response_valid:
            if not accepted_lanes:
                raise CheckerError(
                    f"tick {tick}: pipeOut.valid=1 without an accepted input lane"
                )
            if response_entrance is None:
                response_entrance = snapshot_value(
                    snapshot, "outputs.pipe_out.bits.entrance"
                )

        observation = CycleObservation(
            tick=tick,
            reset=False,
            offered_lanes=tuple(offered_lanes),
            accepted=tuple(accepted_transactions),
            response_valid=bool(response_valid),
            response_entrance=response_entrance,
        )
        self.checked_cycles += 1
        self.observations.append(observation)
        self.last_observation = observation
        return observation

    def assert_balanced(self) -> None:
        if self._pending:
            raise CheckerError(
                f"{len(self._pending)} accepted transactions remain outstanding"
            )
        for source in SOURCES:
            if self.accepted[source] != self.completed[source]:
                raise CheckerError(
                    f"source {source}: accepted={self.accepted[source]}, "
                    f"completed={self.completed[source]}"
                )
        status = self.scoreboard.status
        if status.failed:
            raise CheckerError(
                f"scoreboard {self.scoreboard.name} recorded {status.failed} failures"
            )

    def summary(self) -> dict[str, Any]:
        return {
            "cycles_checked": self.checked_cycles,
            "offered": dict(self.offered),
            "accepted": dict(self.accepted),
            "completed": dict(self.completed),
            "cancelled": dict(self.cancelled),
            "outstanding": self.outstanding,
            "last_tick": (
                self.last_observation.tick if self.last_observation is not None else None
            ),
        }
