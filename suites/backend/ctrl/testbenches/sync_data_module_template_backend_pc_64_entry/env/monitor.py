"""Same-edge sampler for the 17 read-data outputs and the reset leaf.

The DUT has no response valid or transaction token, so the monitor captures
every exported read-data leaf in the single cycle after an edge and returns one
immutable tuple.  The environment, not the monitor, decides validity and builds
the expected value; the monitor never reads storage or expected state.
"""

from __future__ import annotations

from typing import Tuple

from .bundle import DATA_WIDTH, READ_PORTS, DUTBundle

DATA_MASK = (1 << DATA_WIDTH) - 1


class Monitor:
    """Capture all read-data outputs together for one post-edge cycle."""

    def __init__(self, dut: object, bundle: DUTBundle) -> None:
        self.dut = dut
        self.bundle = bundle
        self.samples = 0

    def capture(self) -> Tuple[Tuple[int, ...], int]:
        """Return ``(rdata_per_port, reset)`` sampled in the same cycle."""

        rdata = tuple(
            int(getattr(self.dut, spec.rdata.name).value) & DATA_MASK
            for spec in READ_PORTS
        )
        reset = int(getattr(self.dut, "reset").value) & 1
        self.samples += 1
        return rdata, reset
