"""Sample-side monitor for the IssuePipeFaluFmul environment.

The monitor owns every output channel.  On each sampling edge it takes an
immutable snapshot of *all* output channels before any consumer inspects it, so
the checker and coverage see the same values and no channel is skipped because
another response is awaited first.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import MappingProxyType
from typing import Dict, List, Mapping, Tuple

from .bundle import OUTPUT_CHANNELS


@dataclass(frozen=True)
class OutSnapshot:
    """Immutable per-edge view of every observed output channel."""

    cycle: int
    channels: Mapping[str, Mapping[str, int]]

    def channel(self, name: str) -> Mapping[str, int]:
        return self.channels[name]

    @property
    def response(self) -> Mapping[str, int]:
        return self.channels["response"]

    @property
    def fpread(self) -> Mapping[str, int]:
        return self.channels["fpread"]

    @property
    def wakeup(self) -> Mapping[str, int]:
        return self.channels["wakeup"]

    @property
    def ex0(self) -> Mapping[str, int]:
        return self.channels["ex0"]

    @property
    def writeback(self) -> Mapping[str, int]:
        return self.channels["writeback"]


class OutputMonitor:
    """Own and snapshot the five output channels."""

    def __init__(self, bundles):
        self.bundles = bundles
        self.channels = {
            channel: bundles.claim_monitor("monitor.%s" % channel, channel)
            for channel in OUTPUT_CHANNELS
        }
        self.history: List[OutSnapshot] = []

    def capture(self, cycle: int) -> OutSnapshot:
        sampled = {
            channel: MappingProxyType(dict(bundle.sample().as_dict()))
            for channel, bundle in self.channels.items()
        }
        snapshot = OutSnapshot(cycle=cycle, channels=MappingProxyType(sampled))
        self.history.append(snapshot)
        return snapshot

    def latest(self) -> OutSnapshot:
        if not self.history:
            raise RuntimeError("no output snapshot has been captured yet")
        return self.history[-1]


def dispatch_identity(ex0: Mapping[str, int]) -> Tuple[int, int, int, int]:
    """Identity carried by an ``out_ex0`` dispatch snapshot."""
    return (
        int(ex0["out_ex0_bits_ctrl_robIdx_flag"]),
        int(ex0["out_ex0_bits_ctrl_robIdx_value"]),
        int(ex0["out_ex0_bits_ctrl_robIdx_isFormer"]),
        int(ex0["out_ex0_bits_ctrl_uopIdx"]),
    )


__all__ = ["OutSnapshot", "OutputMonitor", "dispatch_identity"]
