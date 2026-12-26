"""Environment-chain checker for LrScEvent.

This checks that the offered input stimulus reaches the physical pins and is
captured once per rising edge by the input monitor, using Toffee Scoreboard for
structural comparison. It is an environment self-check, not a DUT functional
oracle: the DUT has no output ports and the current build has no DPI-call
observation path (see env.require_dpi_observation()).
"""

from __future__ import annotations

from toffee import Scoreboard

from transactions import InputEdgeObservation

ALL_INPUT_PINS = (
    "clock",
    "reset",
    "io_valid",
    "io_bits_valid",
    "io_bits_success",
    "io_bits_coreid",
)


class EnvironmentChainChecker:
    """Compare offered edge expectations with the monitored input snapshot."""

    def __init__(self) -> None:
        self.scoreboard = Scoreboard("lrscevent.input_edge_chain")
        self.checked = 0
        self._last_tick: int | None = None

    def check_edge(
        self,
        expected: dict[str, int],
        observation: InputEdgeObservation,
    ) -> None:
        if set(expected) != set(ALL_INPUT_PINS):
            raise ValueError(
                f"expected edge shape mismatch: {sorted(expected)}"
            )
        if observation.phase != "RISING_STABLE":
            raise AssertionError(
                f"input snapshot phase must be RISING_STABLE, got {observation.phase!r}"
            )
        actual = observation.pin_values()
        self.scoreboard.check(expected=dict(expected), actual=actual)
        if observation.clock != 1:
            raise AssertionError(
                f"rising edge snapshot must see clock=1, got {observation.clock}"
            )
        if self._last_tick is not None and observation.tick <= self._last_tick:
            raise AssertionError(
                f"monitor ticks must strictly increase per edge: "
                f"previous={self._last_tick}, current={observation.tick}"
            )
        self._last_tick = observation.tick
        self.checked += 1
