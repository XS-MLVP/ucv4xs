"""Immutable response snapshot monitor for the combinational PMPChecker.

Toffee's ``SamplingMonitor`` is tied to a clock trigger; PMPChecker has no
clock or valid handshake, so its contract samples the five outputs together
once the combinational network is stable.  This monitor is the single consumer
of the response Bundle: it calls ``Bundle.sample()`` once and decodes an
immutable snapshot together with the sampled width of each output, never
driving pins.
"""

from __future__ import annotations

from suites.memblock.mmu.testbenches.pmp_checker.env.ucagent.transactions import RESPONSE_NAMES, Response


class ResponseMonitor:
    """Capture the five PMPChecker response outputs from one Bundle snapshot."""

    def __init__(self, outputs):
        self._outputs = outputs

    def snapshot(self):
        """Return one immutable BundleValue snapshot of all response pins."""
        return self._outputs.sample()

    def decode(self, snapshot):
        """Decode a previously captured snapshot without reading live pins."""
        values = {}
        widths = []
        for name in RESPONSE_NAMES:
            word = snapshot[f"resp_{name}"]
            values[name] = int(word.as_int())
            widths.append(int(word.width))
        return Response(widths=tuple(widths), **values)

    def capture(self):
        """Sample and decode the first stable response snapshot."""
        return self.decode(self.snapshot())
