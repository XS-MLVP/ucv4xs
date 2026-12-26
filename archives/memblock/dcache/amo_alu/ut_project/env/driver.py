"""Toffee driver for the AMOALU combinational input ports.

The driver owns the four real input leaves `io_mask`, `io_cmd`, `io_lhs`
and `io_rhs`.  `SignalDriver` claims those leaves with the owning
`Execution` reactor (so a second driver claiming the same leaf fails), and
`AmoaluBundle.claim_driver` additionally enforces the AMOALU single-owner
table.  Inputs are configured with `AsImmWrite()`; `send()` writes the
complete input vector through the Bundle and waits for a `CombStable`
trigger, which asks the single Execution pump to evaluate the combinational
logic and sample the stable phase.  The driver never steps a clock and never
reads DUT outputs to choose inputs.
"""

from __future__ import annotations

from typing import Any

from toffee import CombStable, SignalDriver, XEvent, XEventKind

from .bundle import AMOALU_INPUT_PORTS, AmoaluBundle
from transactions import AmoaluRequest


class AmoaluInputDriver(SignalDriver[AmoaluRequest]):
    """Drive one complete AMOALU input vector per transaction."""

    def __init__(self, bundle: AmoaluBundle, *, name: str = "amoalu_input") -> None:
        if not isinstance(bundle, AmoaluBundle):
            raise TypeError("AmoaluInputDriver requires an AmoaluBundle")
        self.bundle = bundle
        self._input_signals = tuple(
            bundle[name] for name in AMOALU_INPUT_PORTS
        )
        super().__init__(self._input_signals, name=name)
        self._bundle_claimed = False
        self._imm_mode_configured = False

    def _claim(self) -> None:
        if self._claimed:
            super()._claim()
            return
        self.bundle.claim_driver(self.name)
        self._bundle_claimed = True
        try:
            super()._claim()
            if not self._imm_mode_configured:
                for signal in self._driven_signals:
                    configure = getattr(signal, "AsImmWrite", None)
                    if not callable(configure):
                        raise TypeError(
                            f"input port {getattr(signal, 'mName', signal)!r} "
                            "does not support AsImmWrite()"
                        )
                    configure()
                self._imm_mode_configured = True
        except BaseException:
            if self._bundle_claimed:
                self.bundle.release_driver(self.name)
                self._bundle_claimed = False
            super().close()
            raise

    def close(self) -> None:
        if self._bundle_claimed:
            self.bundle.release_driver(self.name)
            self._bundle_claimed = False
        super().close()

    async def send(self, transaction: AmoaluRequest) -> XEvent:
        """Apply one input vector and return the COMB_STABLE completion event.

        The input mapping is written atomically by the Bundle after checking
        the caller owns the four input ports.  `await CombStable()` is the
        only advancement request: the active Execution pump performs the
        combinational evaluation and publishes the stable phase to the
        output monitor subscription.
        """

        if not isinstance(transaction, AmoaluRequest):
            raise TypeError("AmoaluInputDriver.send requires an AmoaluRequest")
        self._claim()
        self.bundle.drive_inputs(transaction.as_port_mapping(), owner=self.name)
        event = await CombStable()
        if getattr(event, "kind", None) is not XEventKind.COMB_STABLE:
            raise RuntimeError(
                f"expected COMB_STABLE completion event, got {event!r}"
            )
        return event


__all__ = ["AmoaluInputDriver"]
