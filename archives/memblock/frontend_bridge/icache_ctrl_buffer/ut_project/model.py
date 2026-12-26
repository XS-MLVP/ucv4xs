"""Independent software FIFO model for ICacheCtrlBuffer.

The model is driven only by the contract-level handshake history observed on
the producer and consumer control signals.  It uses two ordinary Python deques
of depth 2 per channel (total capacity 4), with no combinational bypass: an
entry accepted at an edge enters stage 1, can hand off to stage 2 at the next
edge, and can be delivered no earlier than the following edge.  It never reads
DUT internal pointers or output values to generate expected data.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from typing import Any, Generic, TypeVar

T = TypeVar("T")


class ModelInvariantError(RuntimeError):
    """Raised when the software FIFO model itself would exceed its contract."""


@dataclass(frozen=True, slots=True)
class ModelEntry(Generic[T]):
    sequence: int
    item: T
    accepted_tick: int | None = None


class ChannelFifoModel(Generic[T]):
    """Two 2-deep stages with independent registered occupancy state."""

    STAGE_DEPTH = 2
    CAPACITY = 4

    def __init__(self, channel: str) -> None:
        self.channel = channel
        self._stage1: deque[ModelEntry[T]] = deque()
        self._stage2: deque[ModelEntry[T]] = deque()
        self._next_sequence = 0
        self.accepted_total = 0
        self.delivered_total = 0
        self.reset_epochs = 0

    def reset(self) -> None:
        self._stage1.clear()
        self._stage2.clear()
        self.accepted_total = 0
        self.delivered_total = 0
        self.reset_epochs += 1

    @property
    def in_ready(self) -> bool:
        return len(self._stage1) < self.STAGE_DEPTH

    @property
    def out_valid(self) -> bool:
        return len(self._stage2) > 0

    @property
    def head(self) -> ModelEntry[T] | None:
        return self._stage2[0] if self._stage2 else None

    @property
    def outstanding(self) -> int:
        return len(self._stage1) + len(self._stage2)

    @property
    def stage1_count(self) -> int:
        return len(self._stage1)

    @property
    def stage2_count(self) -> int:
        return len(self._stage2)

    def snapshot_state(self) -> dict[str, Any]:
        return {
            "channel": self.channel,
            "stage1": [entry.sequence for entry in self._stage1],
            "stage2": [entry.sequence for entry in self._stage2],
            "in_ready": self.in_ready,
            "out_valid": self.out_valid,
            "accepted_total": self.accepted_total,
            "delivered_total": self.delivered_total,
        }

    def expected_before_edge(self) -> tuple[bool, bool, ModelEntry[T] | None]:
        """Return (in_ready, out_valid, head) for the upcoming rising edge."""

        return self.in_ready, self.out_valid, self.head

    def step(
        self,
        *,
        input_item: T | None,
        input_valid: bool,
        output_ready: bool,
        tick: int | None = None,
    ) -> tuple[bool, bool, ModelEntry[T] | None]:
        """Advance both stages for one edge using only external controls.

        Returns (accepted, delivered, delivered_entry).  Acceptance requires input_valid and the
        registered stage-1 not-full condition; delivery requires output_ready
        and the registered stage-2 nonempty condition.  The stage-1 -> stage-2
        handoff is decided from the pre-edge registered stage occupancies.
        """

        accept = bool(input_valid and self.in_ready)
        if accept and input_item is None:
            raise ModelInvariantError(
                f"{self.channel}: accepted input without a transaction payload"
            )
        expired = bool(self._stage1 and len(self._stage2) < self.STAGE_DEPTH)
        deliver = bool(output_ready and self.out_valid)
        delivered_entry = self._stage2[0] if deliver else None

        handoff_entry = self._stage1[0] if expired else None
        if expired:
            self._stage1.popleft()
        new_entry = None
        if accept:
            new_entry = ModelEntry(
                sequence=self._next_sequence,
                item=input_item,
                accepted_tick=tick,
            )
            self._next_sequence += 1
            self._stage1.append(new_entry)
            self.accepted_total += 1
        if deliver:
            self._stage2.popleft()
            self.delivered_total += 1
        if handoff_entry is not None:
            self._stage2.append(handoff_entry)

        if len(self._stage1) > self.STAGE_DEPTH or len(self._stage2) > self.STAGE_DEPTH:
            raise ModelInvariantError(
                f"{self.channel}: stage depth exceeded: "
                f"stage1={len(self._stage1)} stage2={len(self._stage2)}"
            )
        if self.outstanding > self.CAPACITY:
            raise ModelInvariantError(
                f"{self.channel}: capacity exceeded: {self.outstanding}"
            )
        return accept, deliver, delivered_entry


class ICacheCtrlBufferModel:
    """Independent models for both independent buffer channels."""

    def __init__(self) -> None:
        self.a: ChannelFifoModel[Any] = ChannelFifoModel("A")
        self.d: ChannelFifoModel[Any] = ChannelFifoModel("D")

    def reset(self) -> None:
        self.a.reset()
        self.d.reset()

    def finish_errors(self) -> list[str]:
        errors = []
        for model in (self.a, self.d):
            if model.outstanding != 0:
                errors.append(
                    f"{model.channel}: {model.outstanding} accepted entry(ies) still "
                    f"outstanding (stage1={model.stage1_count}, stage2={model.stage2_count})"
                )
            if model.accepted_total != model.delivered_total:
                errors.append(
                    f"{model.channel}: accepted_total={model.accepted_total} "
                    f"!= delivered_total={model.delivered_total}"
                )
        return errors


__all__ = [
    "ChannelFifoModel",
    "ICacheCtrlBufferModel",
    "ModelEntry",
    "ModelInvariantError",
]
