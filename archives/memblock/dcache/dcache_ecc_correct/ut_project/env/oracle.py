"""Minimal independent input-history oracle for DCacheEccCorrect transactions.

The oracle is derived from the verification specification rules O-TAG-XOR,
O-HOLD, O-RESET, O-DATA-XOR and O-MASK (all currently inferred/open in derive
mode).  It only consumes transaction inputs and the model's own history; it
never reads DUT outputs or internal state.
"""

from __future__ import annotations

from dataclasses import dataclass

from .bundle import N_WAYS


@dataclass(frozen=True)
class TagExpectation:
    """Expected tag result and acceptance classification for one clock edge."""

    corrected_tags: tuple[int, ...]
    accepted: bool
    acceptance: str


class DCacheEccReference:
    """Input-history reference for the registered tag path and comb data path."""

    def __init__(self) -> None:
        self._captured_tags: tuple[int, ...] = (0,) * N_WAYS
        self._captured_masks: tuple[int, ...] = (0,) * N_WAYS
        self._captured_valid = False
        self._reset_active = False

    @property
    def captured_valid(self) -> bool:
        return self._captured_valid

    @property
    def reset_active(self) -> bool:
        return self._reset_active

    def clear_async_reset(self) -> None:
        """Apply the current-RTL async active-high reset to the tag history."""

        self._captured_tags = (0,) * N_WAYS
        self._captured_masks = (0,) * N_WAYS
        self._captured_valid = False
        self._reset_active = True

    def release_reset(self) -> None:
        """Release reset without changing the cleared history."""

        self._reset_active = False

    def expected_tags(self) -> tuple[int, ...]:
        """Return expected corrected tags for the current history state."""

        if self._reset_active:
            return (0,) * N_WAYS
        return tuple(
            tag ^ mask
            for tag, mask in zip(self._captured_tags, self._captured_masks)
        )

    @staticmethod
    def expected_data(data, masks) -> tuple[int, ...]:
        """Return the combinational corrected data expected from current inputs."""

        return tuple(int(value) ^ int(mask) for value, mask in zip(data, masks))

    def on_tag_edge(
        self,
        *,
        tags,
        masks,
        enable: int,
        reset: int,
    ) -> TagExpectation:
        """Advance the tag history for one rising edge and return its expectation."""

        if int(reset):
            self.clear_async_reset()
            return TagExpectation(self.expected_tags(), False, "reset_priority")
        self._reset_active = False
        if int(enable):
            self._captured_tags = tuple(int(value) for value in tags)
            self._captured_masks = tuple(int(value) for value in masks)
            self._captured_valid = True
            return TagExpectation(self.expected_tags(), True, "enabled_edge")
        return TagExpectation(self.expected_tags(), False, "hold_disabled")


__all__ = ["DCacheEccReference", "TagExpectation"]
