"""Independent reference model and edge checker for the WbFuBusyTable windows.

The oracle is derived from the provided, confirmed contract
``WbFuBusyTable_RTL/WbFuBusyTable.md`` (P-SHIFT / P-SET / P-CHANNEL / P-RESET)
and the accepted input history.  It never reads a DUT internal register and it
does not import the RTL shift/or expression; the Python update below is written
from the contract's words:

* every non-reset rising edge moves each 12-bit window one lane toward bit 0 and
  shifts a 0 into bit 11;
* an accepted ``valid`` set at ``bits`` 0..11 ORs that single lane into the
  shifted value; ``bits`` 12..15 are accepted but set nothing;
* a high ``reset`` clears both windows and dominates the same edge.

The checker learns ``expected`` only from the accepted ``valid``/``bits`` levels
of each sampled edge, compares both channels on that edge, and raises on the
first mismatch so a real failure is not hidden behind later bookkeeping.
"""

WIDTH = 12
MASK = (1 << WIDTH) - 1
CHANNELS = (3, 4)


class WindowMismatch(AssertionError):
    """A sampled window disagrees with the independent input history."""

    def __init__(self, *, channel, edge, expected, actual, accepted, reset):
        self.channel = channel
        self.edge = edge
        self.expected = expected
        self.actual = actual
        self.accepted = accepted
        self.reset = reset
        super().__init__(
            f"busy{channel} mismatch at accepted edge {edge}: "
            f"expected=0x{expected:03x} actual=0x{actual:03x} "
            f"(reset={int(bool(reset))}, valid={int(bool(accepted[0]))}, "
            f"bits={accepted[1]})"
        )


class WindowReferenceModel:
    """Accepted-input window model, independent of the DUT implementation."""

    def __init__(self):
        self._window = {channel: 0 for channel in CHANNELS}
        self.edges = 0

    def reset(self):
        self._window = {channel: 0 for channel in CHANNELS}

    def peek(self, channel):
        return self._window[channel]

    def step(self, *, reset, inputs):
        """Advance one accepted non/held-reset rising edge.

        ``inputs`` maps each channel to ``(valid, bits)`` exactly as accepted on
        that edge.  Returns the expected window per channel after the edge.
        """
        self.edges += 1
        if reset:
            self.reset()
            return dict(self._window)
        for channel in CHANNELS:
            valid, bits = inputs[channel]
            shifted = self._window[channel] >> 1
            if valid and 0 <= bits < WIDTH:
                shifted |= 1 << bits
            self._window[channel] = shifted & MASK
        return dict(self._window)


class WindowChecker:
    """Compare every sampled edge and asynchronous reset phase to the model."""

    def __init__(self, model=None):
        self.model = model or WindowReferenceModel()
        self.checked_edges = 0
        self.checked_resets = 0
        self.first_mismatch = None

    def check_edge(self, snapshot):
        reset = bool(int(snapshot["reset"]))
        inputs = {
            channel: (
                int(snapshot[f"ch{channel}_valid"]),
                int(snapshot[f"ch{channel}_bits"]),
            )
            for channel in CHANNELS
        }
        expected = self.model.step(reset=reset, inputs=inputs)
        actual = {channel: int(snapshot[f"busy{channel}"]) for channel in CHANNELS}
        self.checked_edges += 1
        for channel in CHANNELS:
            if actual[channel] != expected[channel]:
                error = WindowMismatch(
                    channel=channel,
                    edge=self.checked_edges,
                    expected=expected[channel],
                    actual=actual[channel],
                    accepted=inputs[channel],
                    reset=reset,
                )
                if self.first_mismatch is None:
                    self.first_mismatch = error
                raise error
        return expected

    def check_reset_assert(self, snapshot):
        """A high reset clears both windows without waiting for a clock edge."""
        self.model.reset()
        self.checked_resets += 1
        for channel in CHANNELS:
            actual = int(snapshot[f"busy{channel}"])
            if actual != 0:
                error = WindowMismatch(
                    channel=channel,
                    edge=f"reset-assert-{self.checked_resets}",
                    expected=0,
                    actual=actual,
                    accepted=(0, 0),
                    reset=True,
                )
                if self.first_mismatch is None:
                    self.first_mismatch = error
                raise error

    def finish(self):
        if self.first_mismatch is not None:
            raise self.first_mismatch
        return {
            "checked_edges": self.checked_edges,
            "checked_resets": self.checked_resets,
        }
