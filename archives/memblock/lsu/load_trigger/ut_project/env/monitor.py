"""Observation monitor for the MemTrigger combinational DUT.

The monitor subclasses Toffee SamplingMonitor, subscribes to the CombStable
evaluation phase, captures an immutable snapshot of all real input ports and
the single triggerAction output through the validated Bundle, and delivers
each snapshot exactly once to its single consumer.  It never drives any pin.
"""

from __future__ import annotations

from typing import Any

from toffee import CombStable, SamplingMonitor

from coverage import snapshot_from_ports

from .bundle import MemTriggerPorts, read_flat_ports

__all__ = ["MemTriggerMonitor"]


class MemTriggerMonitor(SamplingMonitor):
    """Lossless all-channel snapshot monitor on the combinational stable phase."""

    def __init__(self, ports: MemTriggerPorts, *, capacity: int = 64):
        self.ports = ports
        self.captured_count = 0
        super().__init__(
            CombStable(),
            capture=self._capture,
            delivery="lossless",
            capacity=capacity,
        )

    def _capture(self, event: Any):
        values = read_flat_ports(self.ports)
        snapshot = snapshot_from_ports(values)
        self.captured_count += 1
        return snapshot
