"""Single transaction driver for the seven WbDataPath request lanes.

The DUT has no ready/valid backpressure, so one call drives the complete
seven-lane ``wb_req`` aggregate for one rising edge.  Inputs are written with
the native immediate setter so the value is present at the very next sampled
edge (a scheduled write would only take effect one edge later and would shift
the observed latency).  The driver keeps the payload stable across the
sampling edge and does not restore idle while that edge is evaluated; the
environment drives the next payload before every following edge.

The reset path first forces all ``wen=0`` to honor ``R-INPUT-CONTRACT``.
"""

from toffee import Bundle, ClockCycles, SignalDriver
from toffee.data import iter_data_leaves


def _write_immediate(node, value, path):
    if isinstance(node, Bundle):
        remaining = set(node.fields)
        if set(value) != remaining:
            raise ValueError(
                f"{path} drive fields mismatch: missing={sorted(remaining - set(value))}, "
                f"unexpected={sorted(set(value) - remaining)}"
            )
        for name in node.fields:
            _write_immediate(node[name], value[name], f"{path}.{name}")
        return
    immediate = getattr(node, "ImmSet", None)
    if callable(immediate):
        immediate(int(value))
        return
    setter = getattr(node, "Set", None)
    if callable(setter):
        setter(int(value))
        return
    raise TypeError(f"{path} has no immediate or settable write interface")


class WbDataPathDriver(SignalDriver):
    """One aggregate driver for ``wb_req.L0..L6`` (never per-test pin writes)."""

    def __init__(self, clock, request_bundle):
        signals = [signal for _, signal in iter_data_leaves(request_bundle, "wb_req")]
        super().__init__(signals, name="wb_req")
        self.clock = clock
        self.bits = request_bundle

    def drive(self, payload) -> None:
        """Drive an all-lane payload without advancing the clock."""

        self._claim()
        _write_immediate(self.bits, payload, "wb_req")

    async def send(self, payload):
        """Drive one payload and return at the post-edge rising observation."""

        self.drive(payload)
        return await ClockCycles(self.clock, 1)
