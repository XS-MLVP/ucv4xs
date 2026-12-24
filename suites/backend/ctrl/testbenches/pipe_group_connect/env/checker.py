"""Comparison layer built on the Toffee Scoreboard.

Every expected value arrives from `env.model` or from the same-cycle exported
acceptance formula; the checker never reads the DUT to build an answer.  The
Toffee `Scoreboard` provides the direct comparison and the pytest-native
`ScoreboardMismatch` failure, so an injected one-field error fails exactly at
the comparison point instead of being masked by setup.
"""
from __future__ import annotations

from typing import Dict, Tuple

from toffee import Scoreboard

from .model import expected_can_acc
from .transactions import CycleSnapshot, ModelState


class PipeChecker:
    """Field-per-lane state check plus the acceptance/ready invariant."""

    def __init__(self, lane_fields: Tuple[Tuple[str, ...], ...], name: str = "pipegroupconnect.env") -> None:
        self.lane_fields = lane_fields
        self.board = Scoreboard(name)
        self.checked_cycles = 0
        self.checked_fields = 0
        self.first_response_lane = None
        self.first_response_cycle = None

    def check_state(self, expected: ModelState, snapshot: CycleSnapshot, cycle: int) -> None:
        """Compare expected post-edge valid and (valid-gated) payload."""
        for lane in range(len(self.lane_fields)):
            self.board.check(
                expected=int(expected.valid[lane]),
                actual=int(snapshot.out_valid[lane]),
            )
            if int(expected.valid[lane]):
                wanted = {name: int(expected.bits[lane][name]) for name in self.lane_fields[lane]}
                seen = {name: int(snapshot.out_bits[lane][name]) for name in self.lane_fields[lane]}
                self.board.check(expected=wanted, actual=seen)
                self.checked_fields += len(wanted)
            if (
                int(snapshot.out_valid[lane])
                and self.first_response_lane is None
            ):
                self.first_response_lane = lane
                self.first_response_cycle = cycle
        self.checked_cycles += 1

    def check_async_valid_clear(self, snapshot: CycleSnapshot) -> None:
        """O7: an asynchronous reset must show every egress valid low.

        Payload bits are not interpreted while valid is low, and ingress ready
        is intentionally not judged here because RQ-RESET-READY is open.
        """
        for lane in range(len(self.lane_fields)):
            self.board.check(
                expected=0,
                actual=int(snapshot.out_valid[lane]),
            )
        self.checked_cycles += 1

    def check_accept_ready(self, snapshot: CycleSnapshot, cycle: int) -> None:
        """O1: every ingress ready equals the same-cycle canAcc."""
        expected = expected_can_acc(snapshot.out_all_fire, snapshot.out_valid_mask)
        for lane in range(len(self.lane_fields)):
            self.board.check(
                expected=int(expected),
                actual=int(snapshot.in_ready[lane]),
            )

    def check_all_fire_domain(self, snapshot: CycleSnapshot) -> None:
        """O10: a high all-fire must be accompanied by 8 valid&ready lanes.

        Called only for the legal-environment invariant.  A violation is
        reported by the caller as an environment error, never as a DUT fail.
        """
        if not int(snapshot.out_all_fire):
            return
        completed = snapshot.out_valid_mask & snapshot.out_ready_mask
        if completed != (1 << len(self.lane_fields)) - 1:
            raise AssertionError(
                "illegal io_outAllFire observation during a legal run"
            )
