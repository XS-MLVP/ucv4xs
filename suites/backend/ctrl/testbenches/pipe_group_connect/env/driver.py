"""Single physical ingress/control writer for the PipeGroupConnect DUT.

Ownership split (PortOwnership in `env.bundle`):

* the upstream mock owns the *values* offered on ingress valid/bits;
* this driver is the only object that writes those values to the real pins;
* egress ready, reset, flush and io_outAllFire are environment-driven.

Keeping one writer avoids a second component racing the same pin.  Writes go
through Toffee `Bundle.drive` (payload shape and DUT-output protection) and
through the bound XData `value` property for the 1-bit control leaves.

Write timing: the shared XClock flushes a scheduled port write *after* the
rising-edge evaluation, so a plain `.value =` drive is seen by the design one
edge late.  Every environment-driven pin is therefore switched to the XData
immediate write mode at construction, and the one promoter's drive then belongs
to the very edge it samples.
"""
from __future__ import annotations

from typing import Mapping

from .transactions import (
    LANES,
    CycleInputs,
    EnvContractError,
    check_payload_shape,
    require_bit,
    require_lane,
)


def _force_immediate(signal) -> None:
    """Make this pin's next write visible before the next rising edge."""
    mode = getattr(type(signal), "Imme", None)
    setter = getattr(signal, "SetWriteMode", None)
    if mode is not None and callable(setter):
        setter(mode)


class IngressDriver:
    """Writes one cycle of legal inputs to the already-bound DUT bundle."""

    def __init__(self, bundle) -> None:
        self.bundle = bundle
        self._bits_nodes = tuple(
            bundle["ingress"][lane]["bits"] for lane in range(LANES)
        )
        self._in_valid = tuple(
            bundle["ingress"][lane]["valid"] for lane in range(LANES)
        )
        self._out_ready = tuple(
            bundle["egress"][lane]["ready"] for lane in range(LANES)
        )
        self._reset = bundle["control"]["reset"]
        self._flush = bundle["control"]["flush"]
        self._out_all_fire = bundle["control"]["out_all_fire"]
        for node in (self._reset, self._flush, self._out_all_fire):
            _force_immediate(node)
        for lane in range(LANES):
            _force_immediate(self._in_valid[lane])
            _force_immediate(self._out_ready[lane])
            for _, leaf in self._bits_nodes[lane].leaves():
                _force_immediate(leaf)

    def drive_payload(self, lane: int, bits: Mapping[str, int]) -> None:
        """Drive every ingress payload field of one lane exactly once.

        Missing or unknown fields are rejected here as well, so the single pin
        writer can never silently drop an extra key or zero-fill a missing one.
        Validation happens before any pin is written.
        """
        lane = require_lane(lane)
        expected = tuple(self._bits_nodes[lane].fields)
        payload = check_payload_shape(
            expected, lane, bits, error_cls=EnvContractError
        )
        self._bits_nodes[lane].drive(payload)

    def drive(self, inputs: CycleInputs) -> None:
        self._reset.value = int(inputs.reset) & 1
        self._flush.value = int(inputs.flush) & 1
        self._out_all_fire.value = int(inputs.out_all_fire) & 1
        for lane in range(LANES):
            self._in_valid[lane].value = int(inputs.in_valid[lane]) & 1
            self.drive_payload(lane, inputs.in_bits[lane])
            self._out_ready[lane].value = int(inputs.out_ready[lane]) & 1

    def drive_quiet(self) -> None:
        """Drive an empty, back-pressured ingress while reset is applied."""
        self._reset.value = 1
        self._flush.value = 0
        self._out_all_fire.value = 0
        for lane in range(LANES):
            self._in_valid[lane].value = 0
            self._out_ready[lane].value = 0

    def force_reset(self, level: int) -> None:
        """Set the asynchronous reset level immediately, without a clock edge.

        This is used only by the O7 between-edge observer so that the reset
        assertion reaches the pins between two rising edges.  It writes no
        other pin and does not advance the clock; the single promoter remains
        `env.step` for every data-path edge.
        """
        self._reset.value = require_bit("reset", level)
