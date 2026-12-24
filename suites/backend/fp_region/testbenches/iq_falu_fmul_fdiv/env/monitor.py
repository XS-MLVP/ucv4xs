"""Passive egress monitor: immutable issue snapshots on each rising edge.

The monitor never drives pins.  It samples the bound egress ``Bundle`` at the
rising edge, converts the live values into an immutable ``IssueSample`` and
retains it for the consumption path that performs the independent comparison.
"""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

from .transactions import IssueSample

__all__ = ["IssueMonitor"]


class IssueMonitor:
    def __init__(self, env) -> None:
        self.env = env
        self.tick = 0
        self.samples: list[IssueSample] = []
        self.enabled = False
        self.monitor = SamplingMonitor(RisingEdge(env.clock), capture=self._capture,
                                       capacity=8192)

    def _capture(self, event) -> IssueSample:
        self.tick += 1
        value = self.env.issue_bundle.sample().as_dict()
        sample = IssueSample(
            tick=self.tick,
            valid=int(value.pop("valid")),
            bits={name: int(raw) for name, raw in value.items()},
        )
        if self.enabled:
            self.samples.append(sample)
        return sample

    def take(self) -> list[IssueSample]:
        taken, self.samples = self.samples, []
        return taken

    def valid_samples(self) -> list[IssueSample]:
        return [sample for sample in self.samples if sample.valid]

    def clear(self) -> None:
        self.samples.clear()
