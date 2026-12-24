"""Same-edge output snapshot monitor for the IssuePipeVstd_1 environment.

One :class:`toffee.SamplingMonitor` captures every output channel on the single
``clock`` rising edge.  The capture returns an immutable
:class:`~env.transactions.OutputSnapshot`; there is exactly one consumer (the
environment), which feeds the snapshot to the independent checker.  Coverage is
registered separately on the same Execution sampling edge.
"""

from __future__ import annotations

from typing import Mapping

from toffee import RisingEdge, SamplingMonitor
from toffee.data import Bundle

from .transactions import OutputSnapshot, snapshot_from_bundles


def make_output_monitor(dut, output_bundles: Mapping[str, Bundle], *, capacity: int = 128) -> SamplingMonitor:
    """Build the single lossless output sampler bound to ``dut.clock``."""

    bundles = dict(output_bundles)
    if not bundles:
        raise ValueError("output monitor requires at least one output channel bundle")

    def capture(event) -> OutputSnapshot:  # noqa: ARG001 - trigger event is informational
        return snapshot_from_bundles({name: bundle.sample() for name, bundle in bundles.items()})

    return SamplingMonitor(
        RisingEdge(dut.clock),
        capture=capture,
        delivery="lossless",
        capacity=capacity,
    )
