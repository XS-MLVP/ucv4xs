"""Passive output monitor for the FpRegFile environment.

FpRegFile has no ready/valid response channel: read data and debug outputs are
combinational levels that are only meaningful after the address latch / write
edge has settled.  Toffee ``SamplingMonitor`` triggers on an edge, but the
sample must be taken after ``CombStable`` and both a pre-edge and a post-edge
snapshot are required for same-cycle visibility.  This monitor therefore
exposes one explicit ``capture()`` path backed by an immutable ``Bundle``
snapshot; the environment is the single consumer, so no queue or second
consumer can steal an event.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Tuple


@dataclass(frozen=True)
class OutputSnapshot:
    read_data: Tuple[int, ...]
    debug: Tuple[int, ...]


class FpRegFileOutputMonitor:
    """Capture an immutable snapshot of the real output pins."""

    def __init__(self, ports):
        self.ports = ports
        self._execution = None

    def start(self, execution) -> None:
        self._execution = execution

    async def aclose(self) -> None:
        self._execution = None

    def capture(self) -> OutputSnapshot:
        values = self.ports.observe.sample().as_dict()
        read_data = tuple(int(item) for item in values["read_data"])
        debug = tuple(int(item) for item in values["debug"])
        return OutputSnapshot(read_data=read_data, debug=debug)
