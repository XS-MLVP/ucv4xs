"""Single consumer of same-edge MemCtrl pin snapshots.

One `SamplingMonitor` on the single rising edge captures all 153 real pins in
one synchronous read and hands the immutable snapshot to exactly one consumer
(the checker and the coverage sampling live in that same consumer call).  No
other component receives from this monitor, so a response/observation cannot
be stolen by a second reader.
"""

from __future__ import annotations

from collections import deque
from typing import Callable, Deque, Optional

from toffee import RisingEdge, SamplingMonitor

from .bundle import MemCtrlBundle
from .transactions import MemCtrlSnapshot, snapshot_from_bundle


class MemCtrlMonitor(SamplingMonitor[MemCtrlSnapshot]):
    """Sample every exported pin on the rising edge, in one pass."""

    def __init__(
        self,
        dut: object,
        *,
        clock: object,
        consumer: Optional[Callable[[MemCtrlSnapshot], None]] = None,
        name: str = "memctrl_monitor",
        delivery: str = "latest",
        capacity: int = 1,
        history: int = 4096,
    ) -> None:
        self.name = name
        self.pins = MemCtrlBundle.from_dut(dut)
        self.consumer = consumer
        self.history: Deque[MemCtrlSnapshot] = deque(maxlen=history)
        self.observations = 0
        self.consumer_errors: list[BaseException] = []

        def capture(event: object) -> MemCtrlSnapshot:
            snapshot = snapshot_from_bundle(
                self.pins, self.observations, tick=getattr(event, "tick", -1)
            )
            self.observations += 1
            self.history.append(snapshot)
            if self.consumer is not None:
                try:
                    self.consumer(snapshot)
                except BaseException as error:  # keep the sampler alive
                    self.consumer_errors.append(error)
            return snapshot

        super().__init__(
            RisingEdge(clock), capture=capture, delivery=delivery, capacity=capacity
        )
