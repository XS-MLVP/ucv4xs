"""Same-edge output sampler for LsqEnqCtrl.

`SamplingMonitor` captures a synchronous, immutable snapshot at the real
rising-edge sample phase.  The capture callback only reads the bound output
Bundle (all 168 leaves) and never mutates or advances the design, so one
observation per advanced cycle is produced without an extra clock step.
"""

from __future__ import annotations

from toffee import RisingEdge, SamplingMonitor

import suites.backend.ctrl.testbenches.lsq_enq_ctrl.transactions as tx


def make_monitor(clock, outputs_bundle):
    """Create the sampler over every declared output leaf.

    `clock` is the backend's XClock so the observation phase is exactly the
    Execution's rising-edge sample phase.
    """

    def capture(_event):
        return tx.OutputSnapshot.from_bundle(outputs_bundle.sample())

    return SamplingMonitor(
        RisingEdge(clock),
        capture=capture,
        delivery="lossless",
        capacity=64,
    )
